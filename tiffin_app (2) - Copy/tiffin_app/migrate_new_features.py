"""
Database migration for new features:
- Multi-item orders
- Subscription plans
- User addresses
- Order items table
- Subscription cancellation calendar
- Delivery charges and commission
"""
import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), 'tiffin.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    # Add fields to mess_owners for registration
    print("Updating mess_owners table...")
    cursor.execute("PRAGMA table_info(mess_owners)")
    owner_columns = [row[1] for row in cursor.fetchall()]
    
    if 'mess_name' not in owner_columns:
        cursor.execute("ALTER TABLE mess_owners ADD COLUMN mess_name TEXT")
    if 'mess_address' not in owner_columns:
        cursor.execute("ALTER TABLE mess_owners ADD COLUMN mess_address TEXT")
    if 'documents' not in owner_columns:
        cursor.execute("ALTER TABLE mess_owners ADD COLUMN documents TEXT")
    if 'status' not in owner_columns:
        cursor.execute("ALTER TABLE mess_owners ADD COLUMN status TEXT DEFAULT 'pending'")
    
    # Create order_items table for multi-item orders
    print("Creating order_items table...")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders_enhanced(id)
        )
    ''')
    
    # Add fields to orders_enhanced for multi-item support
    print("Updating orders_enhanced table...")
    cursor.execute("PRAGMA table_info(orders_enhanced)")
    order_columns = [row[1] for row in cursor.fetchall()]
    
    if 'items_json' not in order_columns:
        cursor.execute("ALTER TABLE orders_enhanced ADD COLUMN items_json TEXT")
    if 'delivery_charge' not in order_columns:
        cursor.execute("ALTER TABLE orders_enhanced ADD COLUMN delivery_charge REAL DEFAULT 0")
    if 'admin_commission' not in order_columns:
        cursor.execute("ALTER TABLE orders_enhanced ADD COLUMN admin_commission REAL DEFAULT 0")
    if 'delivery_boy_payment' not in order_columns:
        cursor.execute("ALTER TABLE orders_enhanced ADD COLUMN delivery_boy_payment REAL DEFAULT 0")
    
    # Create subscription_plans table
    print("Creating subscription_plans table...")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS subscription_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mess_id INTEGER NOT NULL,
            plan_type TEXT NOT NULL CHECK(plan_type IN ('weekly', 'monthly', '3-month', '6-month', 'annual')),
            price REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (mess_id) REFERENCES mess(id)
        )
    ''')
    
    # Update subscriptions table
    print("Updating subscriptions table...")
    cursor.execute("PRAGMA table_info(subscriptions)")
    sub_columns = [row[1] for row in cursor.fetchall()]
    
    if 'deposit_amount' not in sub_columns:
        cursor.execute("ALTER TABLE subscriptions ADD COLUMN deposit_amount REAL DEFAULT 0")
    if 'remaining_balance' not in sub_columns:
        cursor.execute("ALTER TABLE subscriptions ADD COLUMN remaining_balance REAL DEFAULT 0")
    if 'penalty_charges' not in sub_columns:
        cursor.execute("ALTER TABLE subscriptions ADD COLUMN penalty_charges REAL DEFAULT 0")
    if 'cancelled_days' not in sub_columns:
        cursor.execute("ALTER TABLE subscriptions ADD COLUMN cancelled_days TEXT")
    
    # Create subscription_cancellations table
    print("Creating subscription_cancellations table...")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS subscription_cancellations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subscription_id INTEGER NOT NULL,
            cancelled_date DATE NOT NULL,
            penalty_charge REAL DEFAULT 5,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (subscription_id) REFERENCES subscriptions(id)
        )
    ''')
    
    # Update user_addresses table if needed
    print("Checking user_addresses table...")
    cursor.execute("PRAGMA table_info(user_addresses)")
    addr_columns = [row[1] for row in cursor.fetchall()]
    
    if not addr_columns:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_addresses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                address_line1 TEXT NOT NULL,
                address_line2 TEXT,
                city TEXT NOT NULL,
                state TEXT NOT NULL,
                pincode TEXT NOT NULL,
                phone TEXT NOT NULL,
                is_default INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
    else:
        required_cols = {
            'user_id': "ALTER TABLE user_addresses ADD COLUMN user_id INTEGER",
            'address_line1': "ALTER TABLE user_addresses ADD COLUMN address_line1 TEXT",
            'address_line2': "ALTER TABLE user_addresses ADD COLUMN address_line2 TEXT",
            'city': "ALTER TABLE user_addresses ADD COLUMN city TEXT",
            'state': "ALTER TABLE user_addresses ADD COLUMN state TEXT",
            'pincode': "ALTER TABLE user_addresses ADD COLUMN pincode TEXT",
            'phone': "ALTER TABLE user_addresses ADD COLUMN phone TEXT",
            'is_default': "ALTER TABLE user_addresses ADD COLUMN is_default INTEGER DEFAULT 0",
            'created_at': "ALTER TABLE user_addresses ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
        }
        for col, ddl in required_cols.items():
            if col not in addr_columns:
                try:
                    cursor.execute(ddl)
                except sqlite3.Error as e:
                    print(f"Skipping add column {col}: {e}")
    
    # Add min_price and max_price to mess table (calculated fields, but store for performance)
    print("Updating mess table...")
    cursor.execute("PRAGMA table_info(mess)")
    mess_columns = [row[1] for row in cursor.fetchall()]
    
    if 'min_price' not in mess_columns:
        cursor.execute("ALTER TABLE mess ADD COLUMN min_price REAL")
    if 'max_price' not in mess_columns:
        cursor.execute("ALTER TABLE mess ADD COLUMN max_price REAL")
    
    conn.commit()
    print("\n✅ New features migration completed successfully!")
    print("   - Updated mess_owners table")
    print("   - Created order_items table")
    print("   - Updated orders_enhanced table")
    print("   - Created subscription_plans table")
    print("   - Updated subscriptions table")
    print("   - Created subscription_cancellations table")
    print("   - Updated user_addresses table")
    print("   - Updated mess table with min/max prices")
    
except sqlite3.Error as e:
    print(f"❌ Error during migration: {e}")
    conn.rollback()
finally:
    conn.close()

