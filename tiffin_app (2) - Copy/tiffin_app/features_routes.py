"""
Additional routes for enhanced features:
- Enhanced ordering with delivery and payment options
- Subscription management
- Payment processing
- Order tracking
"""
from flask import Flask, render_template, request, redirect, url_for, jsonify, session
import sqlite3
from datetime import datetime, timedelta
import os

# This will be imported into app.py
def register_feature_routes(app, get_db_func):
    """Register all feature routes with the Flask app"""
    
    # Enhanced Order Route
    @app.route('/order/enhanced', methods=['POST'])
    def enhanced_order():
        db = get_db_func()
        data = request.form
        
        user = data.get('user')
        mess_id = int(data.get('mess_id'))
        item = data.get('item')
        quantity = int(data.get('quantity', 1))
        delivery_type = data.get('delivery_type')
        payment_type = data.get('payment_type', 'postpaid')  # prepaid or postpaid
        payment_method = data.get('payment_method', 'cash on delivery')  # card, upi, wallet, netbanking, or COD
        is_bulk = data.get('is_bulk_order') == '1'
        special_instructions = data.get('special_instructions', '')
        
        # Get item price
        menu_item = db.execute(
            "SELECT price FROM menu WHERE mess_id = ? AND item = ?",
            (mess_id, item)
        ).fetchone()
        
        if not menu_item:
            return jsonify({"error": "Item not found"}), 400
        
        item_price = menu_item['price']
        subtotal = item_price * quantity
        
        # Calculate bulk discount (10% if bulk order with 10+ items)
        discount = 0
        if is_bulk and quantity >= 10:
            discount = subtotal * 0.1
        
        # Calculate delivery charge (₹30 for home delivery)
        delivery_charge = 0
        if delivery_type == 'home delivery':
            delivery_charge = 30
        
        # Calculate total
        total_price = subtotal - discount + delivery_charge
        
        # Build delivery address
        delivery_address = data.get('delivery_address', '')
        if delivery_address:
            city = data.get('city', '')
            pincode = data.get('pincode', '')
            landmark = data.get('landmark', '')
            if city or pincode:
                delivery_address += f", {city} {pincode}".strip()
            if landmark:
                delivery_address += f" (Near {landmark})"
        
        # Insert order
        cursor = db.execute("""
            INSERT INTO orders_enhanced 
            (user, mess_id, item, quantity, total_price, delivery_type, 
             delivery_address, payment_method, is_bulk_order, special_instructions, order_status, payment_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
        """, (
            user, mess_id, item, quantity, total_price, delivery_type,
            delivery_address, payment_method, is_bulk, special_instructions,
            'pending' if payment_type == 'prepaid' else 'completed'
        ))
        
        order_id = cursor.lastrowid
        db.commit()
        
        # Create delivery record if home delivery
        if delivery_type == 'home delivery':
            db.execute("""
                INSERT INTO deliveries (order_id, delivery_address, contact_phone, status)
                VALUES (?, ?, ?, 'pending')
            """, (order_id, delivery_address, data.get('phone', '')))
            db.commit()
        
        # Process payment based on payment type
        if payment_type == 'prepaid' and payment_method:
            # Create payment record for prepaid
            transaction_id = f"TXN{order_id}{int(datetime.now().timestamp())}"
            payment_gateway = payment_method  # card, upi, wallet, netbanking
            
            db.execute("""
                INSERT INTO payments (order_id, user, amount, payment_method, payment_gateway, transaction_id, status)
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """, (order_id, user, total_price, 'online payment', payment_gateway, transaction_id))
            db.commit()
            
            # Store payment details if provided
            if data.get('card_number'):
                # In production, encrypt this data
                pass
            
            # Redirect to payment confirmation page
            return redirect(url_for('process_payment', order_id=order_id))
        else:
            # Postpaid (COD) - update order status
            db.execute("""
                UPDATE orders_enhanced SET order_status = 'confirmed', payment_status = 'pending'
                WHERE id = ?
            """, (order_id,))
            db.commit()
        
        return redirect(url_for('order_success', order_id=order_id))
    
    # Order Success Page
    @app.route('/order/success/<int:order_id>')
    def order_success(order_id):
        db = get_db_func()
        order = db.execute("""
            SELECT o.*, m.name as mess_name, m.photo as mess_photo
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            WHERE o.id = ?
        """, (order_id,)).fetchone()
        
        if not order:
            return "Order not found", 404
        
        return render_template('order_success.html', order=order)
    
    # Process Payment
    @app.route('/payment/process/<int:order_id>')
    def process_payment(order_id):
        db = get_db_func()
        order = db.execute("""
            SELECT o.*, m.name as mess_name
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            WHERE o.id = ?
        """, (order_id,)).fetchone()
        
        if not order:
            return "Order not found", 404
        
        payment = db.execute("""
            SELECT * FROM payments WHERE order_id = ? ORDER BY created_at DESC LIMIT 1
        """, (order_id,)).fetchone()
        
        # Get payment gateway from payment record or order
        payment_gateway = None
        if payment and payment.get('payment_gateway'):
            payment_gateway = payment['payment_gateway']
        elif order.get('payment_method'):
            payment_gateway = order['payment_method']
        
        return render_template('payment.html', order=order, payment=payment, payment_gateway=payment_gateway)
    
    # Payment Confirmation
    @app.route('/payment/confirm/<int:order_id>', methods=['POST'])
    def confirm_payment(order_id):
        db = get_db_func()
        data = request.form
        
        # Simulate payment processing (in real app, integrate with payment gateway)
        payment = db.execute("""
            SELECT * FROM payments WHERE order_id = ? ORDER BY created_at DESC LIMIT 1
        """, (order_id,)).fetchone()
        
        if payment:
            # Update payment status
            db.execute("""
                UPDATE payments SET status = 'completed', 
                payment_gateway = ? WHERE id = ?
            """, (data.get('payment_gateway', 'demo'), payment['id']))
            
            # Update order status
            db.execute("""
                UPDATE orders_enhanced SET order_status = 'confirmed', payment_status = 'completed'
                WHERE id = ?
            """, (order_id,))
            db.commit()
        
        return redirect(url_for('order_success', order_id=order_id))
    
    # Order Tracking
    @app.route('/order/track/<int:order_id>')
    def track_order(order_id):
        db = get_db_func()
        order = db.execute("""
            SELECT o.*, m.name as mess_name, m.photo as mess_photo
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            WHERE o.id = ?
        """, (order_id,)).fetchone()
        
        if not order:
            return "Order not found", 404
        
        delivery = db.execute("""
            SELECT * FROM deliveries WHERE order_id = ? ORDER BY created_at DESC LIMIT 1
        """, (order_id,)).fetchone()
        
        return render_template('order_tracking.html', order=order, delivery=delivery)
    
    # My Orders
    @app.route('/my-orders')
    def my_orders():
        user = request.args.get('user', 'guest')
        db = get_db_func()
        orders = db.execute("""
            SELECT o.*, m.name as mess_name, m.photo as mess_photo
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            WHERE o.user = ?
            ORDER BY o.created_at DESC
        """, (user,)).fetchall()
        
        return render_template('my_orders.html', orders=orders, user=user)
    
    # Subscription Management
    @app.route('/subscription/create', methods=['POST'])
    def create_subscription():
        db = get_db_func()
        data = request.form
        
        user = data.get('user')
        mess_id = int(data.get('mess_id'))
        plan_type = data.get('plan_type')
        meal_type = data.get('meal_type')
        start_date = data.get('start_date')
        
        # Calculate end date based on plan
        start = datetime.strptime(start_date, '%Y-%m-%d')
        if plan_type == 'daily':
            end_date = start + timedelta(days=1)
        elif plan_type == 'weekly':
            end_date = start + timedelta(weeks=1)
        else:  # monthly
            end_date = start + timedelta(days=30)
        
        cursor = db.execute("""
            INSERT INTO subscriptions (user, mess_id, plan_type, meal_type, start_date, end_date, status)
            VALUES (?, ?, ?, ?, ?, ?, 'active')
        """, (user, mess_id, plan_type, meal_type, start_date, end_date.strftime('%Y-%m-%d')))
        
        subscription_id = cursor.lastrowid
        db.commit()
        
        return redirect(url_for('subscription_details', subscription_id=subscription_id))
    
    # Subscription Details
    @app.route('/subscription/<int:subscription_id>')
    def subscription_details(subscription_id):
        db = get_db_func()
        subscription = db.execute("""
            SELECT s.*, m.name as mess_name, m.photo as mess_photo
            FROM subscriptions s
            JOIN mess m ON s.mess_id = m.id
            WHERE s.id = ?
        """, (subscription_id,)).fetchone()
        
        if not subscription:
            return "Subscription not found", 404
        
        cancellations = db.execute("""
            SELECT * FROM subscription_cancellations WHERE subscription_id = ? ORDER BY cancelled_date
        """, (subscription_id,)).fetchall()
        total_penalty = sum(c['penalty_charge'] for c in cancellations) if cancellations else 0
        
        return render_template('subscription_details.html', subscription=subscription, cancellations=cancellations, total_penalty=total_penalty)
    
    # My Subscriptions
    @app.route('/my-subscriptions')
    def my_subscriptions():
        user = request.args.get('user', 'guest')
        db = get_db_func()
        subscriptions = db.execute("""
            SELECT s.*, m.name as mess_name, m.photo as mess_photo
            FROM subscriptions s
            JOIN mess m ON s.mess_id = m.id
            WHERE s.user = ?
            ORDER BY s.created_at DESC
        """, (user,)).fetchall()
        
        return render_template('my_subscriptions.html', subscriptions=subscriptions, user=user)
    
    # Cancel Subscription
    @app.route('/subscription/cancel/<int:subscription_id>', methods=['POST'])
    def cancel_subscription(subscription_id):
        db = get_db_func()
        db.execute("""
            UPDATE subscriptions SET status = 'cancelled' WHERE id = ?
        """, (subscription_id,))
        db.commit()
        
        return redirect(url_for('my_subscriptions', user=request.form.get('user', 'guest')))
    
    # Route to show order form
    @app.route('/order/<int:mess_id>')
    def show_order_form(mess_id):
        db = get_db_func()
        mess = db.execute("SELECT * FROM mess WHERE id=?", (mess_id,)).fetchone()
        if not mess:
            return "Mess not found", 404
        
        menu = db.execute("SELECT * FROM menu WHERE mess_id=?", (mess_id,)).fetchall()
        default_address = None
        if 'user_id' in session:
            try:
                cols = [row[1] for row in db.execute("PRAGMA table_info(user_addresses)").fetchall()]
                if 'user_id' in cols:
                    addr = db.execute("""
                        SELECT * FROM user_addresses WHERE user_id = ? AND is_default = 1 LIMIT 1
                    """, (session['user_id'],)).fetchone()
                    if addr:
                        default_address = addr
            except Exception:
                pass
        return render_template('order_form.html', mess=mess, menu=menu, default_address=default_address)
    
    @app.route('/subscription/cancel-day/<int:subscription_id>', methods=['POST'], endpoint='subscription_add_cancel_day')
    def add_cancel_day(subscription_id):
        db = get_db_func()
        cancelled_date = request.form.get('cancelled_date')
        penalty = float(request.form.get('penalty', 5))
        db.execute("""
            INSERT INTO subscription_cancellations (subscription_id, cancelled_date, penalty_charge)
            VALUES (?, ?, ?)
        """, (subscription_id, cancelled_date, penalty))
        db.execute("""
            UPDATE subscriptions SET penalty_charges = COALESCE(penalty_charges,0) + ?
            WHERE id = ?
        """, (penalty, subscription_id))
        db.commit()
        return redirect(url_for('subscription_details', subscription_id=subscription_id))
    
    @app.route('/subscription/cancel-day/<int:subscription_id>', methods=['POST'])
    def add_cancel_day(subscription_id):
        db = get_db_func()
        cancelled_date = request.form.get('cancelled_date')
        penalty = float(request.form.get('penalty', 5))
        db.execute("""
            INSERT INTO subscription_cancellations (subscription_id, cancelled_date, penalty_charge)
            VALUES (?, ?, ?)
        """, (subscription_id, cancelled_date, penalty))
        db.execute("""
            UPDATE subscriptions SET penalty_charges = COALESCE(penalty_charges,0) + ?
            WHERE id = ?
        """, (penalty, subscription_id))
        db.commit()
        return redirect(url_for('subscription_details', subscription_id=subscription_id))
    
    return app

