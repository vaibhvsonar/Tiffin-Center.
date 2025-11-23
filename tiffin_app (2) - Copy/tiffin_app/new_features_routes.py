"""
New Features Routes:
1. Mess Owner Registration
2. Multi-item orders
3. Enhanced order flow
4. Subscription plans
5. User addresses
6. Enhanced dashboards
"""
from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash
import sqlite3
import json
from datetime import datetime, timedelta
from auth_routes import hash_password

def register_new_features_routes(app, get_db_func):
    """Register all new feature routes"""
    
    # ==================== 1. MESS OWNER REGISTRATION ====================
    
    @app.route('/owner/register', methods=['GET', 'POST'])
    def owner_register():
        """Mess owner registration page"""
        if request.method == 'POST':
            db = get_db_func()
            
            # Get form data
            owner_name = request.form.get('owner_name')
            mess_name = request.form.get('mess_name')
            username = request.form.get('username')
            password = request.form.get('password')
            email = request.form.get('email')
            phone = request.form.get('phone')
            address = request.form.get('address')
            
            # Check if username exists
            existing = db.execute(
                "SELECT COUNT(*) FROM mess_owners WHERE username = ?",
                (username,)
            ).fetchone()[0]
            
            if existing > 0:
                flash('Username already exists', 'error')
                return render_template('owner_register.html')
            
            # Create mess owner account
            db.execute("""
                INSERT INTO mess_owners (username, password_hash, full_name, email, phone, mess_name, mess_address, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
            """, (username, hash_password(password), owner_name, email, phone, mess_name, address))
            
            db.commit()
            
            flash('Registration successful! Please wait for admin approval.', 'success')
            return redirect(url_for('owner_login'))
        
        return render_template('owner_register.html')
    

    # ==================== USER REGISTRATION ====================

    @app.route('/user/register', methods=['GET', 'POST'])
    def user_register():
        """Normal user registration page"""
        if request.method == 'POST':
            db = get_db_func()

            full_name = request.form.get('full_name')
            username = request.form.get('username')
            password = request.form.get('password')
            email = request.form.get('email')
            phone = request.form.get('phone')

            # Check if username exists
            existing = db.execute(
                "SELECT COUNT(*) FROM users WHERE username = ?",
                (username,)
            ).fetchone()[0]

            if existing > 0:
                flash('Username already exists', 'error')
                return render_template('user_register.html')

            # Insert user
            db.execute("""
                INSERT INTO users (full_name, username, password_hash, email, phone)
                VALUES (?, ?, ?, ?, ?)
            """, (full_name, username, hash_password(password), email, phone))

            db.commit()

            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))

        return render_template('user_register.html')

    
    # ==================== OWNER: CREATE MESS ====================
    
    @app.route('/owner/create_mess', methods=['GET', 'POST'])
    @app.route('/owner/create-mess', methods=['GET', 'POST'])
    def owner_create_mess():
        if 'owner_id' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('owner_login'))
        db = get_db_func()
        import os
        from datetime import datetime
        if request.method == 'POST':
            name = request.form.get('name') or request.form.get('mess_name')
            cuisine_tags = request.form.get('cuisine_tags') or request.form.get('mess_type')
            desc_src = request.form.get('description')
            if not desc_src:
                addr = request.form.get('address')
                desc_src = f"Address: {addr}" if addr else ''
            try:
                price_level = int(float(request.form.get('price_level') or request.form.get('price') or 0))
            except (TypeError, ValueError):
                price_level = 0
            photo_path = '/static/img/placeholder.png'
            upload_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
            os.makedirs(upload_dir, exist_ok=True)
            file = request.files.get('photo') or request.files.get('mess_image')
            if file and file.filename:
                ext = os.path.splitext(file.filename)[1].lower()
                if ext in ['.jpg', '.jpeg', '.png', '.gif']:
                    filename = f"mess_{session['owner_id']}_{int(datetime.now().timestamp())}{ext}"
                    fullpath = os.path.join(upload_dir, filename)
                    file.save(fullpath)
                    photo_path = f"/static/uploads/{filename}"
            db.execute("""
                INSERT INTO mess (name, description, cuisine_tags, price_level, avg_rating, photo)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (name, desc_src, cuisine_tags, price_level, 0.0, photo_path))
            mess_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
            db.execute("UPDATE mess_owners SET mess_id = ? WHERE id = ?", (mess_id, session['owner_id']))
            db.commit()
            session['mess_id'] = mess_id
            flash('Mess created successfully!', 'success')
            return redirect(url_for('owner_dashboard'))
        return render_template('owner_create_mess.html')


    
    # ==================== 2. MY MESS PAGE (ENHANCED) ====================
    
    @app.route('/owner/my-mess')
    def owner_my_mess():
        """Enhanced 'My Mess' page with rating and price info"""
        if 'owner_id' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('owner_login'))
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        
        if not mess_id:
            flash('No mess assigned', 'error')
            return redirect(url_for('owner_dashboard'))
        
        # Get mess details
        mess = db.execute("SELECT * FROM mess WHERE id = ?", (mess_id,)).fetchone()
        
        # Calculate overall rating from reviews
        rating_data = db.execute("""
            SELECT AVG(score) as avg_rating, COUNT(*) as total_reviews
            FROM rating WHERE mess_id = ?
        """, (mess_id,)).fetchone()
        
        avg_rating = rating_data['avg_rating'] or 0
        total_reviews = rating_data['total_reviews'] or 0
        
        # Get min and max menu prices
        price_data = db.execute("""
            SELECT MIN(price) as min_price, MAX(price) as max_price
            FROM menu WHERE mess_id = ?
        """, (mess_id,)).fetchone()
        
        min_price = price_data['min_price'] or 0
        max_price = price_data['max_price'] or 0
        
        # Update mess table with calculated prices
        db.execute("""
            UPDATE mess SET min_price = ?, max_price = ?, avg_rating = ?
            WHERE id = ?
        """, (min_price, max_price, round(avg_rating, 1), mess_id))
        db.commit()
        
        # Get menu items
        menu = db.execute("SELECT * FROM menu WHERE mess_id = ?", (mess_id,)).fetchall()
        
        return redirect(url_for('owner_dashboard'))
    
    # ==================== 3. MULTI-ITEM ORDER PAGE ====================
    
    @app.route('/order/<int:mess_id>')
    def order_page(mess_id):
        """Order page with checkboxes for multiple items"""
        db = get_db_func()
        mess = db.execute("SELECT * FROM mess WHERE id = ?", (mess_id,)).fetchone()
        if not mess:
            return "Mess not found", 404
        
        menu = db.execute("SELECT * FROM menu WHERE mess_id = ?", (mess_id,)).fetchall()
        
        # Get user's default address if logged in (schema-safe)
        default_address = None
        if 'user_id' in session:
            try:
                cols = [row[1] for row in db.execute("PRAGMA table_info(user_addresses)").fetchall()]
                if 'user_id' in cols:
                    address = db.execute("""
                        SELECT * FROM user_addresses 
                        WHERE user_id = ? AND is_default = 1
                        LIMIT 1
                    """, (session['user_id'],)).fetchone()
                    if address:
                        default_address = address
            except Exception:
                pass
        
        return render_template('order_form.html',
                             mess=mess,
                             menu=menu,
                             default_address=default_address)
    
    @app.route('/order/place', methods=['POST'])
    def place_order():
        """Place order with multiple items"""
        if 'user_id' not in session:
            flash('Please login to place order', 'error')
            return redirect(url_for('login'))
        
        db = get_db_func()
        user_id = session['user_id']
        
        # Get form data
        mess_id = int(request.form.get('mess_id'))
        items_json = request.form.get('items_json')  # JSON array of {item, quantity, price}
        delivery_type = request.form.get('delivery_type', 'takeaway')
        delivery_address = request.form.get('delivery_address', '')
        special_instructions = request.form.get('special_instructions', '')
        
        # Parse items
        items = json.loads(items_json) if items_json else []
        if not items:
            flash('Please select at least one item', 'error')
            return redirect(url_for('order_page', mess_id=mess_id))
        
        # Calculate totals
        subtotal = sum(item['price'] * item['quantity'] for item in items)
        delivery_charge = 30 if delivery_type == 'home delivery' else 0
        total_price = subtotal + delivery_charge
        
        # Calculate commission (5% admin)
        admin_commission = total_price * 0.05
        delivery_boy_payment = delivery_charge * 0.8 if delivery_charge > 0 else 0  # 80% to delivery boy
        
        # Get mess owner
        mess_owner = db.execute(
            "SELECT id FROM mess_owners WHERE mess_id = ? LIMIT 1",
            (mess_id,)
        ).fetchone()
        mess_owner_id = mess_owner['id'] if mess_owner else None
        
        # Create order
        cursor = db.execute("""
            INSERT INTO orders_enhanced 
            (user_id, user, mess_id, mess_owner_id, item, quantity, total_price,
             delivery_type, delivery_address, payment_method, payment_status,
             order_status, items_json, delivery_charge, admin_commission, delivery_boy_payment,
             special_instructions)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'online payment', 'pending',
                    'pending', ?, ?, ?, ?, ?)
        """, (
            user_id, session['username'], mess_id, mess_owner_id,
            items[0]['item'], sum(item['quantity'] for item in items), total_price,
            delivery_type, delivery_address, items_json, delivery_charge,
            admin_commission, delivery_boy_payment, special_instructions
        ))
        
        order_id = cursor.lastrowid
        
        # Create order items
        for item in items:
            db.execute("""
                INSERT INTO order_items (order_id, item_name, quantity, price)
                VALUES (?, ?, ?, ?)
            """, (order_id, item['item'], item['quantity'], item['price']))
        
        db.commit()
        
        flash('Order placed successfully!', 'success')
        return redirect(url_for('order_success', order_id=order_id))
    
    @app.route('/order/placed/<int:order_id>')
    def order_placed_success(order_id):
        """Order success page"""
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        db = get_db_func()
        order = db.execute("""
            SELECT o.*, m.name as mess_name
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            WHERE o.id = ? AND o.user_id = ?
        """, (order_id, session['user_id'])).fetchone()
        
        if not order:
            return "Order not found", 404
        
        # Get order items
        items = db.execute("""
            SELECT * FROM order_items WHERE order_id = ?
        """, (order_id,)).fetchall()
        
        return render_template('order_placed_success.html', order=order, items=items)
    
    # ==================== 4. USER ADDRESSES ====================
    
    @app.route('/user/addresses', methods=['GET', 'POST'])
    def user_addresses():
        """User address management page"""
        if 'user_id' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('login'))
        
        db = get_db_func()
        user_id = session['user_id']
        
        if request.method == 'POST':
            action = request.form.get('action')
            
            if action == 'add':
                address_line1 = request.form.get('address_line1')
                address_line2 = request.form.get('address_line2', '')
                city = request.form.get('city')
                state = request.form.get('state')
                pincode = request.form.get('pincode')
                phone = request.form.get('phone')
                is_default = request.form.get('is_default') == '1'
                
                # If this is default, unset other defaults
                if is_default:
                    db.execute("""
                        UPDATE user_addresses SET is_default = 0 WHERE user_id = ?
                    """, (user_id,))
                
                db.execute("""
                    INSERT INTO user_addresses 
                    (user_id, address_line1, address_line2, city, state, pincode, phone, is_default)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (user_id, address_line1, address_line2, city, state, pincode, phone, 1 if is_default else 0))
                db.commit()
                flash('Address added successfully', 'success')
            
            elif action == 'delete':
                addr_id = int(request.form.get('address_id'))
                db.execute("DELETE FROM user_addresses WHERE id = ? AND user_id = ?", (addr_id, user_id))
                db.commit()
                flash('Address deleted successfully', 'success')
            
            elif action == 'set_default':
                addr_id = int(request.form.get('address_id'))
                db.execute("UPDATE user_addresses SET is_default = 0 WHERE user_id = ?", (user_id,))
                db.execute("UPDATE user_addresses SET is_default = 1 WHERE id = ? AND user_id = ?", (addr_id, user_id))
                db.commit()
                flash('Default address updated', 'success')
            
            return redirect(url_for('user_addresses'))
        
        # Get all addresses
        addresses = db.execute("""
            SELECT * FROM user_addresses WHERE user_id = ? ORDER BY is_default DESC, created_at DESC
        """, (user_id,)).fetchall()
        
        return render_template('user/addresses.html', addresses=addresses)
    
    # ==================== 5. SUBSCRIPTION PLANS ====================
    
    @app.route('/owner/subscription-plans', methods=['GET', 'POST'])
    def owner_subscription_plans():
        """Mess owner subscription plans management"""
        if 'owner_id' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('owner_login'))
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        
        if request.method == 'POST':
            plan_type = request.form.get('plan_type')
            price = float(request.form.get('price'))
            
            # Check if plan exists
            existing = db.execute("""
                SELECT id FROM subscription_plans 
                WHERE mess_id = ? AND plan_type = ?
            """, (mess_id, plan_type)).fetchone()
            
            if existing:
                db.execute("""
                    UPDATE subscription_plans SET price = ? WHERE id = ?
                """, (price, existing['id']))
            else:
                db.execute("""
                    INSERT INTO subscription_plans (mess_id, plan_type, price)
                    VALUES (?, ?, ?)
                """, (mess_id, plan_type, price))
            
            db.commit()
            flash('Subscription plan updated successfully', 'success')
            return redirect(url_for('owner_subscription_plans'))
        
        # Get all plans
        plans = db.execute("""
            SELECT * FROM subscription_plans WHERE mess_id = ? ORDER BY 
            CASE plan_type
                WHEN 'weekly' THEN 1
                WHEN 'monthly' THEN 2
                WHEN '3-month' THEN 3
                WHEN '6-month' THEN 4
                WHEN 'annual' THEN 5
            END
        """, (mess_id,)).fetchall()
        
        return render_template('subscription_plans.html', plans=plans)
    
    # ==================== 6. COMPLETE ORDER DETAILS FOR OWNER ====================
    
    @app.route('/owner/order/<int:order_id>')
    def owner_order_details(order_id):
        """Complete order details for mess owner"""
        if 'owner_id' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('owner_login'))
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        
        # Get order with user details
        order = db.execute("""
            SELECT o.*, u.username, u.full_name, u.email, u.phone, m.name as mess_name
            FROM orders_enhanced o
            JOIN users u ON o.user_id = u.id
            JOIN mess m ON o.mess_id = m.id
            WHERE o.id = ? AND o.mess_id = ?
        """, (order_id, mess_id)).fetchone()
        
        if not order:
            flash('Order not found', 'error')
            return redirect(url_for('owner_orders'))
        
        # Get order items
        items = db.execute("""
            SELECT * FROM order_items WHERE order_id = ?
        """, (order_id,)).fetchall()
        
        return render_template('owner/order_details.html', order=order, items=items)
    
    return app

