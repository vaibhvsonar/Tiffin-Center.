"""
Database migration script to add tables for:
- Enhanced orders (with delivery, payment options)
- Subscriptions
- Payments
- Delivery tracking
"""
import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), 'tiffin.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    # Update orders table to include delivery and payment info
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders_enhanced (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT NOT NULL,
            mess_id INTEGER NOT NULL,
            item TEXT NOT NULL,
            quantity INTEGER DEFAULT 1,
            total_price REAL NOT NULL,
            delivery_type TEXT CHECK(delivery_type IN ('home delivery', 'takeaway', 'dine-in')),
            delivery_address TEXT,
            payment_method TEXT CHECK(payment_method IN ('online payment', 'cash on delivery')),
            payment_status TEXT DEFAULT 'pending' CHECK(payment_status IN ('pending', 'completed', 'failed', 'refunded')),
            order_status TEXT DEFAULT 'pending' CHECK(order_status IN ('pending', 'confirmed', 'preparing', 'ready', 'out for delivery', 'delivered', 'cancelled')),
            is_bulk_order INTEGER DEFAULT 0,
            special_instructions TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (mess_id) REFERENCES mess(id)
        )
    ''')
    
    # Subscriptions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT NOT NULL,
            mess_id INTEGER NOT NULL,
            plan_type TEXT CHECK(plan_type IN ('daily', 'weekly', 'monthly')),
            meal_type TEXT CHECK(meal_type IN ('lunch', 'dinner', 'both')),
            start_date DATE NOT NULL,
            end_date DATE,
            status TEXT DEFAULT 'active' CHECK(status IN ('active', 'paused', 'cancelled', 'expired')),
            auto_renew INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (mess_id) REFERENCES mess(id)
        )
    ''')
    
    # Payments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            subscription_id INTEGER,
            user TEXT NOT NULL,
            amount REAL NOT NULL,
            payment_method TEXT NOT NULL,
            transaction_id TEXT UNIQUE,
            status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'completed', 'failed', 'refunded')),
            payment_gateway TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders_enhanced(id),
            FOREIGN KEY (subscription_id) REFERENCES subscriptions(id)
        )
    ''')
    
    # Delivery tracking table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS deliveries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            delivery_person TEXT,
            estimated_time TEXT,
            actual_delivery_time TIMESTAMP,
            status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'assigned', 'picked up', 'in transit', 'delivered', 'failed')),
            delivery_address TEXT NOT NULL,
            contact_phone TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders_enhanced(id)
        )
    ''')
    
    # User addresses table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT NOT NULL,
            address_line1 TEXT NOT NULL,
            address_line2 TEXT,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            pincode TEXT NOT NULL,
            phone TEXT NOT NULL,
            is_default INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Migrate existing orders to enhanced table if needed
    cursor.execute('SELECT COUNT(*) FROM orders_enhanced')
    if cursor.fetchone()[0] == 0:
        cursor.execute('SELECT * FROM orders')
        old_orders = cursor.fetchall()
        for order in old_orders:
            cursor.execute('''
                INSERT INTO orders_enhanced (user, mess_id, item, total_price, delivery_type, payment_method, order_status)
                SELECT ?, ?, ?, 
                       COALESCE((SELECT price FROM menu WHERE mess_id = ? AND item = ?), 0),
                       'takeaway', 'cash on delivery', 'pending'
                WHERE NOT EXISTS (SELECT 1 FROM orders_enhanced WHERE user = ? AND mess_id = ? AND item = ?)
            ''', (order[1], order[2], order[3], order[2], order[3], order[1], order[2], order[3]))
    
    conn.commit()
    print("✅ Database migration completed successfully!")
    print("   - Created orders_enhanced table")
    print("   - Created subscriptions table")
    print("   - Created payments table")
    print("   - Created deliveries table")
    print("   - Created user_addresses table")
    
except sqlite3.Error as e:
    print(f"❌ Error during migration: {e}")
    conn.rollback()
finally:
    conn.close()

