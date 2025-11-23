"""
Authentication and role-based access routes:
- User/Buyer login and dashboard
- Administrator login and dashboard
- Mess Owner login and dashboard
"""
from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash
import sqlite3
import hashlib
from datetime import datetime
import os

def hash_password(password):
    """Hash password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def register_auth_routes(app, get_db_func):
    """Register all authentication and dashboard routes"""
    
    # Helper function to require login
    def require_login():
        if 'user_id' not in session and 'admin_id' not in session and 'owner_id' not in session:
            return redirect(url_for('login'))
        return None
    
    def require_admin():
        if 'admin_id' not in session:
            flash('Access denied. Admin login required.', 'error')
            return redirect(url_for('admin_login'))
        return None
    
    def require_owner():
        if 'owner_id' not in session:
            flash('Access denied. Mess owner login required.', 'error')
            return redirect(url_for('owner_login'))
        return None
    
    # ==================== LOGIN PAGES ====================
    
    @app.route('/login')
    def login():
        if 'user_id' in session:
            return redirect(url_for('user_dashboard'))
        return render_template('login.html', user_type='user')
    
    @app.route('/admin/login')
    def admin_login():
        if 'admin_id' in session:
            return redirect(url_for('admin_dashboard'))
        return render_template('login.html', user_type='admin')
    
    @app.route('/owner/login')
    def owner_login():
        if 'owner_id' in session:
            return redirect(url_for('owner_dashboard'))
        return render_template('login.html', user_type='owner')
    
    # ==================== LOGIN PROCESSING ====================
    
    @app.route('/login/user', methods=['POST'])
    def login_user():
        db = get_db_func()
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = db.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        
        if user and user['password_hash'] == hash_password(password):
            # Update last login
            db.execute(
                "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?",
                (user['id'],)
            )
            db.commit()
            
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['user_type'] = 'user'
            return redirect(url_for('user_dashboard'))
        else:
            flash('Invalid username or password', 'error')
            return redirect(url_for('login'))
    
    @app.route('/login/admin', methods=['POST'])
    def login_admin():
        db = get_db_func()
        username = request.form.get('username')
        password = request.form.get('password')
        
        admin = db.execute(
            "SELECT * FROM administrators WHERE username = ?",
            (username,)
        ).fetchone()
        
        if admin and admin['password_hash'] == hash_password(password):
            # Update last login
            db.execute(
                "UPDATE administrators SET last_login = CURRENT_TIMESTAMP WHERE id = ?",
                (admin['id'],)
            )
            db.commit()
            
            session['admin_id'] = admin['id']
            session['username'] = admin['username']
            session['user_type'] = 'admin'
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid username or password', 'error')
            return redirect(url_for('admin_login'))
    
    @app.route('/login/owner', methods=['POST'])
    def login_owner():
        db = get_db_func()
        username = request.form.get('username')
        password = request.form.get('password')
        
        owner = db.execute(
            "SELECT * FROM mess_owners WHERE username = ?",
            (username,)
        ).fetchone()
        
        if owner and owner['password_hash'] == hash_password(password):
            # Update last login
            db.execute(
                "UPDATE mess_owners SET last_login = CURRENT_TIMESTAMP WHERE id = ?",
                (owner['id'],)
            )
            db.commit()
            
            session['owner_id'] = owner['id']
            session['username'] = owner['username']
            session['user_type'] = 'owner'
            session['mess_id'] = owner['mess_id']
            return redirect(url_for('owner_dashboard'))
        else:
            flash('Invalid username or password', 'error')
            return redirect(url_for('owner_login'))
    
    # ==================== REGISTRATION ====================
    
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            db = get_db_func()
            username = request.form.get('username')
            password = request.form.get('password')
            email = request.form.get('email')
            full_name = request.form.get('full_name')
            phone = request.form.get('phone')
            
            # Check if username exists
            existing = db.execute(
                "SELECT COUNT(*) FROM users WHERE username = ?",
                (username,)
            ).fetchone()[0]
            
            if existing > 0:
                flash('Username already exists', 'error')
                return render_template('register.html')
            
            # Create user
            db.execute("""
                INSERT INTO users (username, password_hash, email, full_name, phone)
                VALUES (?, ?, ?, ?, ?)
            """, (username, hash_password(password), email, full_name, phone))
            db.commit()
            
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        
        return render_template('register.html')
    
    # ==================== LOGOUT ====================
    
    @app.route('/logout')
    def logout():
        session.clear()
        flash('You have been logged out', 'info')
        return redirect(url_for('index'))
    
    # ==================== USER DASHBOARD ====================
    
    @app.route('/user/dashboard')
    def user_dashboard():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        db = get_db_func()
        user_id = session['user_id']
        
        # Get user info
        user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        
        # Get all user's orders (for statistics)
        all_orders = db.execute("""
            SELECT o.*, m.name as mess_name, m.photo as mess_photo
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            WHERE o.user_id = ? OR o.user = ?
            ORDER BY o.created_at DESC
        """, (user_id, user['username'])).fetchall()
        
        # Get recent orders (limit 10)
        orders = all_orders[:10] if len(all_orders) > 10 else all_orders
        
        # Calculate statistics
        total_orders = len(all_orders)
        total_spent = sum(o['total_price'] for o in all_orders if o['payment_status'] == 'completed')
        active_orders = [o for o in all_orders if o['order_status'] not in ['delivered', 'cancelled']]
        completed_orders = [o for o in all_orders if o['order_status'] == 'delivered']
        
        # Get user's subscriptions
        subscriptions = db.execute("""
            SELECT s.*, m.name as mess_name, m.photo as mess_photo
            FROM subscriptions s
            JOIN mess m ON s.mess_id = m.id
            WHERE s.user = ?
            ORDER BY s.created_at DESC
        """, (user['username'],)).fetchall()
        
        active_subscriptions = [s for s in subscriptions if s['status'] == 'active']
        past_subscriptions = [s for s in subscriptions if s['status'] in ['completed', 'cancelled']]
        
        # Get user's ratings (reviews)
        ratings = db.execute("""
            SELECT r.*, m.name as mess_name
            FROM rating r
            JOIN mess m ON r.mess_id = m.id
            WHERE r.user = ?
            ORDER BY r.created_at DESC
        """, (user['username'],)).fetchall()
        
        return render_template('user_dashboard.html', 
                             user=user, 
                             orders=orders,
                             all_orders=all_orders,
                             total_orders=total_orders,
                             total_spent=total_spent,
                             active_orders=active_orders,
                             completed_orders=completed_orders,
                             subscriptions=subscriptions,
                             active_subscriptions=active_subscriptions,
                             past_subscriptions=past_subscriptions,
                             ratings=ratings)
    
    # ==================== ADMIN DASHBOARD ====================
    
    @app.route('/admin/dashboard')
    def admin_dashboard():
        check = require_admin()
        if check:
            return check
        
        db = get_db_func()
        
        # Get all statistics
        total_messes = db.execute("SELECT COUNT(*) FROM mess").fetchone()[0]
        total_orders = db.execute("SELECT COUNT(*) FROM orders_enhanced").fetchone()[0]
        total_users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_subscriptions = db.execute("SELECT COUNT(*) FROM subscriptions").fetchone()[0]
        total_revenue = db.execute("SELECT COALESCE(SUM(total_price), 0) FROM orders_enhanced WHERE payment_status = 'completed'").fetchone()[0]
        
        # Recent orders
        recent_orders = db.execute("""
            SELECT o.*, m.name as mess_name, u.username as user_name
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            LEFT JOIN users u ON o.user = u.username
            ORDER BY o.created_at DESC
            LIMIT 20
        """).fetchall()
        
        # All messes
        all_messes = db.execute("SELECT * FROM mess ORDER BY id DESC").fetchall()
        
        # All users
        all_users = db.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
        # All mess owners
        all_owners = db.execute("SELECT * FROM mess_owners ORDER BY created_at DESC").fetchall()
        
        return render_template('admin_dashboard.html',
                             total_messes=total_messes,
                             total_orders=total_orders,
                             total_users=total_users,
                             total_subscriptions=total_subscriptions,
                             total_revenue=total_revenue,
                             recent_orders=recent_orders,
                             all_messes=all_messes,
                             all_users=all_users,
                             all_owners=all_owners)
    
    # ==================== ADMIN DATA PAGES ====================
    
    @app.route('/admin/orders')
    def admin_orders():
        check = require_admin()
        if check:
            return check
        
        db = get_db_func()
        orders = db.execute("""
            SELECT o.*, m.name as mess_name, u.username as user_name
            FROM orders_enhanced o
            JOIN mess m ON o.mess_id = m.id
            LEFT JOIN users u ON o.user = u.username
            ORDER BY o.created_at DESC
        """).fetchall()
        
        return render_template('admin_orders.html', orders=orders)
    
    @app.route('/admin/messes')
    def admin_messes():
        check = require_admin()
        if check:
            return check
        
        db = get_db_func()
        messes = db.execute("SELECT * FROM mess ORDER BY id DESC").fetchall()
        return render_template('admin_messes.html', messes=messes)
    
    @app.route('/admin/users')
    def admin_users():
        check = require_admin()
        if check:
            return check
        
        db = get_db_func()
        users = db.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
        return render_template('admin_users.html', users=users)

    @app.route('/admin/owners')
    def admin_owners():
        check = require_admin()
        if check:
            return check
        db = get_db_func()
        owners = db.execute("SELECT * FROM mess_owners ORDER BY created_at DESC").fetchall()
        return render_template('admin_owners.html', owners=owners)
    
    @app.route('/admin/subscriptions')
    def admin_subscriptions():
        check = require_admin()
        if check:
            return check
        
        db = get_db_func()
        subscriptions = db.execute("""
            SELECT s.*, m.name as mess_name, u.username as user_name
            FROM subscriptions s
            JOIN mess m ON s.mess_id = m.id
            LEFT JOIN users u ON s.user = u.username
            ORDER BY s.created_at DESC
        """).fetchall()
        
        return render_template('admin_subscriptions.html', subscriptions=subscriptions)
    
    @app.route('/admin/payments')
    def admin_payments():
        check = require_admin()
        if check:
            return check
        
        db = get_db_func()
        payments = db.execute("""
            SELECT p.*, o.item, m.name as mess_name, u.username as user_name
            FROM payments p
            LEFT JOIN orders_enhanced o ON p.order_id = o.id
            LEFT JOIN mess m ON o.mess_id = m.id
            LEFT JOIN users u ON p.user = u.username
            ORDER BY p.created_at DESC
        """).fetchall()
        
        return render_template('admin_payments.html', payments=payments)
    
    @app.route('/admin/deliveries')
    def admin_deliveries():
        check = require_admin()
        if check:
            return check
        
        db = get_db_func()
        deliveries = db.execute("""
            SELECT d.*, o.item, o.user, m.name as mess_name
            FROM deliveries d
            JOIN orders_enhanced o ON d.order_id = o.id
            JOIN mess m ON o.mess_id = m.id
            ORDER BY d.created_at DESC
        """).fetchall()
        
        return render_template('admin_deliveries.html', deliveries=deliveries)
    
    @app.route('/admin/mess/delete/<int:mess_id>', methods=['POST'])
    def admin_delete_mess(mess_id):
        check = require_admin()
        if check:
            return check
        db = get_db_func()
        db.execute("DELETE FROM subscription_cancellations WHERE subscription_id IN (SELECT id FROM subscriptions WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM subscriptions WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM order_items WHERE order_id IN (SELECT id FROM orders_enhanced WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM payments WHERE order_id IN (SELECT id FROM orders_enhanced WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM deliveries WHERE order_id IN (SELECT id FROM orders_enhanced WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM orders_enhanced WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM orders WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM rating WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM menu WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM subscription_plans WHERE mess_id = ?", (mess_id,))
        db.execute("UPDATE mess_owners SET mess_id = NULL WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM mess WHERE id = ?", (mess_id,))
        db.commit()
        flash('Mess deleted successfully', 'success')
        return redirect(url_for('admin_messes'))
    
    # ==================== MESS OWNER DASHBOARD ====================
    
    @app.route('/owner/dashboard')
    def owner_dashboard():
        check = require_owner()
        if check:
            return check
        
        db = get_db_func()
        owner_id = session['owner_id']
        mess_id = session.get('mess_id')
        
        # Get owner info
        owner = db.execute("SELECT * FROM mess_owners WHERE id = ?", (owner_id,)).fetchone()
        
        if not mess_id:
            return render_template('owner_dashboard.html', owner=owner, mess=None, 
                                 orders=[], menu=[], ratings=[])
        
        # Get mess info
        mess = db.execute("SELECT * FROM mess WHERE id = ?", (mess_id,)).fetchone()
        
        # Get orders for this mess
        orders = db.execute("""
            SELECT o.*, u.username as user_name
            FROM orders_enhanced o
            LEFT JOIN users u ON o.user = u.username
            WHERE o.mess_id = ?
            ORDER BY o.created_at DESC
            LIMIT 50
        """, (mess_id,)).fetchall()
        
        # Get menu
        menu = db.execute("SELECT * FROM menu WHERE mess_id = ?", (mess_id,)).fetchall()
        
        # Get ratings
        ratings = db.execute("""
            SELECT * FROM rating WHERE mess_id = ? ORDER BY created_at DESC
        """, (mess_id,)).fetchall()
        
        # Statistics
        total_orders = db.execute("SELECT COUNT(*) FROM orders_enhanced WHERE mess_id = ?", (mess_id,)).fetchone()[0]
        total_revenue = db.execute("SELECT COALESCE(SUM(total_price), 0) FROM orders_enhanced WHERE mess_id = ? AND payment_status = 'completed'", (mess_id,)).fetchone()[0]
        pending_orders = db.execute("SELECT COUNT(*) FROM orders_enhanced WHERE mess_id = ? AND order_status = 'pending'", (mess_id,)).fetchone()[0]
        avg_rating = db.execute("SELECT COALESCE(AVG(score), 0) FROM rating WHERE mess_id = ?", (mess_id,)).fetchone()[0]
        # Price range
        price_range = db.execute("SELECT COALESCE(MIN(price),0) as min_price, COALESCE(MAX(price),0) as max_price FROM menu WHERE mess_id = ?", (mess_id,)).fetchone()
        min_price = price_range['min_price']
        max_price = price_range['max_price']
        
        return render_template('owner_dashboard.html',
                             owner=owner,
                             mess=mess,
                             orders=orders,
                             menu=menu,
                             ratings=ratings,
                             total_orders=total_orders,
                             total_revenue=total_revenue,
                             pending_orders=pending_orders,
                             avg_rating=round(avg_rating, 1) if avg_rating else 0,
                             min_price=min_price,
                             max_price=max_price)
    
    # ==================== MESS OWNER DATA PAGES ====================
    
    @app.route('/owner/orders')
    def owner_orders():
        check = require_owner()
        if check:
            return check
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        
        orders = db.execute("""
            SELECT o.*, u.username as user_name
            FROM orders_enhanced o
            LEFT JOIN users u ON o.user = u.username
            WHERE o.mess_id = ?
            ORDER BY o.created_at DESC
        """, (mess_id,)).fetchall()
        
        return render_template('owner_orders.html', orders=orders)
    
    @app.route('/owner/menu')
    def owner_menu():
        check = require_owner()
        if check:
            return check
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        menu = db.execute("SELECT * FROM menu WHERE mess_id = ? ORDER BY id", (mess_id,)).fetchall()
        mess = db.execute("SELECT * FROM mess WHERE id = ?", (mess_id,)).fetchone()
        
        return render_template('owner_menu.html', menu=menu, mess=mess)
    
    @app.route('/owner/menu/add', methods=['POST'])
    def owner_add_menu_item():
        check = require_owner()
        if check:
            return check
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        item = request.form.get('item')
        price = float(request.form.get('price'))
        
        db.execute("""
            INSERT INTO menu (mess_id, item, price)
            VALUES (?, ?, ?)
        """, (mess_id, item, price))
        db.commit()
        
        price_range = db.execute("SELECT COALESCE(MIN(price),0) as min_price, COALESCE(MAX(price),0) as max_price FROM menu WHERE mess_id = ?", (mess_id,)).fetchone()
        db.execute("UPDATE mess SET min_price = ?, max_price = ? WHERE id = ?", (price_range['min_price'], price_range['max_price'], mess_id))
        db.commit()
        
        flash('Menu item added successfully', 'success')
        return redirect(url_for('owner_menu'))
    
    @app.route('/owner/menu/delete/<int:item_id>', methods=['POST'])
    def owner_delete_menu_item(item_id):
        check = require_owner()
        if check:
            return check
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        
        # Verify item belongs to owner's mess
        item = db.execute("SELECT * FROM menu WHERE id = ? AND mess_id = ?", (item_id, mess_id)).fetchone()
        if item:
            db.execute("DELETE FROM menu WHERE id = ?", (item_id,))
            
            price_range = db.execute("SELECT COALESCE(MIN(price),0) as min_price, COALESCE(MAX(price),0) as max_price FROM menu WHERE mess_id = ?", (mess_id,)).fetchone()
            db.execute("UPDATE mess SET min_price = ?, max_price = ? WHERE id = ?", (price_range['min_price'], price_range['max_price'], mess_id))
            db.commit()
            flash('Menu item deleted successfully', 'success')
        else:
            flash('Menu item not found', 'error')
        
        return redirect(url_for('owner_menu'))
    
    @app.route('/owner/update-order-status/<int:order_id>', methods=['POST'])
    def owner_update_order_status(order_id):
        check = require_owner()
        if check:
            return check
        
        db = get_db_func()
        mess_id = session.get('mess_id')
        new_status = request.form.get('status')
        
        # Verify order belongs to owner's mess
        order = db.execute("SELECT * FROM orders_enhanced WHERE id = ? AND mess_id = ?", (order_id, mess_id)).fetchone()
        if order:
            db.execute("""
                UPDATE orders_enhanced SET order_status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_status, order_id))
            db.commit()
            flash('Order status updated successfully', 'success')
        else:
            flash('Order not found', 'error')
        
        return redirect(url_for('owner_orders'))
    
    @app.route('/owner/mess/delete', methods=['POST'])
    def owner_delete_mess():
        check = require_owner()
        if check:
            return check
        db = get_db_func()
        owner_id = session['owner_id']
        mess_id = session.get('mess_id')
        if not mess_id:
            flash('No mess to delete', 'error')
            return redirect(url_for('owner_dashboard'))
        own = db.execute("SELECT id FROM mess_owners WHERE id = ? AND mess_id = ?", (owner_id, mess_id)).fetchone()
        if not own:
            flash('Access denied', 'error')
            return redirect(url_for('owner_dashboard'))
        db.execute("DELETE FROM subscription_cancellations WHERE subscription_id IN (SELECT id FROM subscriptions WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM subscriptions WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM order_items WHERE order_id IN (SELECT id FROM orders_enhanced WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM payments WHERE order_id IN (SELECT id FROM orders_enhanced WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM deliveries WHERE order_id IN (SELECT id FROM orders_enhanced WHERE mess_id = ?)", (mess_id,))
        db.execute("DELETE FROM orders_enhanced WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM orders WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM rating WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM menu WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM subscription_plans WHERE mess_id = ?", (mess_id,))
        db.execute("UPDATE mess_owners SET mess_id = NULL WHERE mess_id = ?", (mess_id,))
        db.execute("DELETE FROM mess WHERE id = ?", (mess_id,))
        db.commit()
        session['mess_id'] = None
        flash('Your mess has been deleted', 'success')
        return redirect(url_for('owner_dashboard'))

