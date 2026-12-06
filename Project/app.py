import os
import random
import socket
import sqlite3
import math
from io import BytesIO
from datetime import datetime, timedelta, date
from functools import wraps
from ipaddress import ip_address
from urllib.parse import urlsplit, urlunsplit

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
import qrcode
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "cafe_management_secret_key_2024"

# Database Configuration
def get_db_connection():
    conn = sqlite3.connect('cafe_management.db')
    conn.row_factory = sqlite3.Row
    return conn


def ensure_inventory_columns():
    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("PRAGMA table_info(inventory)")
        columns = {row[1] for row in cursor.fetchall()}
        if "date_of_manufacture" not in columns:
            cursor.execute("ALTER TABLE inventory ADD COLUMN date_of_manufacture DATE")
        if "date_of_expiry" not in columns:
            cursor.execute("ALTER TABLE inventory ADD COLUMN date_of_expiry DATE")
        db.commit()
    except Exception as e:
        print(f"Inventory migration skipped: {e}")
    finally:
        cursor.close()
        db.close()


def ensure_loyalty_table():
    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS customer_rewards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                reward_name VARCHAR(100) NOT NULL,
                reward_code VARCHAR(50) NOT NULL,
                reward_type VARCHAR(30) DEFAULT 'coupon',
                status VARCHAR(20) DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at DATE,
                redeemed_at TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
        """)
        cursor.execute("PRAGMA table_info(customer_rewards)")
        columns = {row[1] for row in cursor.fetchall()}
        if "reward_code" not in columns:
            cursor.execute("ALTER TABLE customer_rewards ADD COLUMN reward_code VARCHAR(50) DEFAULT 'CAF-NEW'")
        if "reward_type" not in columns:
            cursor.execute("ALTER TABLE customer_rewards ADD COLUMN reward_type VARCHAR(30) DEFAULT 'coupon'")
        if "status" not in columns:
            cursor.execute("ALTER TABLE customer_rewards ADD COLUMN status VARCHAR(20) DEFAULT 'active'")
        if "expires_at" not in columns:
            cursor.execute("ALTER TABLE customer_rewards ADD COLUMN expires_at DATE")
        if "redeemed_at" not in columns:
            cursor.execute("ALTER TABLE customer_rewards ADD COLUMN redeemed_at TIMESTAMP")
        db.commit()
    except Exception as e:
        print(f"Loyalty table migration skipped: {e}")
    finally:
        cursor.close()
        db.close()


ensure_inventory_columns()
ensure_loyalty_table()

# Login Required Decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session:
            flash("Please login first!", "danger")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session or session.get("role") != "admin":
            flash("Admin access required!", "danger")
            return redirect(url_for("home"))
        return f(*args, **kwargs)
    return decorated_function


def get_lan_ip():
    configured_ip = os.environ.get("CAFE_LAN_IP")
    if configured_ip:
        address = ip_address(configured_ip)
        if address.version != 4 or address.is_loopback or address.is_link_local or address.is_unspecified:
            raise ValueError("CAFE_LAN_IP must be a reachable IPv4 address.")
        return str(address)

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("8.8.8.8", 80))
            address = ip_address(probe.getsockname()[0])
            if not address.is_loopback and not address.is_link_local and not address.is_unspecified:
                return str(address)
        except OSError:
            pass

    try:
        addresses = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        addresses = []

    for result in addresses:
        address = ip_address(result[4][0])
        if not address.is_loopback and not address.is_link_local and not address.is_unspecified:
            return str(address)

    raise RuntimeError("Could not detect a LAN IP. Connect to Wi-Fi or set CAFE_LAN_IP.")


def get_customer_menu_url():
    menu_url = url_for("menu", _external=True)
    parsed_url = urlsplit(menu_url)
    if parsed_url.hostname not in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        return menu_url

    lan_ip = get_lan_ip()
    netloc = f"{lan_ip}:{parsed_url.port}" if parsed_url.port else lan_ip
    return urlunsplit((parsed_url.scheme, netloc, parsed_url.path, parsed_url.query, parsed_url.fragment))

# ==================== HOME & AUTHENTICATION ====================

@app.route("/")
def home():
    if session.get("user"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        message = request.form.get("message")
        
        if name and email and message:
            flash("Thank you for contacting us! We'll get back to you soon.", "success")
            return redirect(url_for("contact"))
        flash("Please fill all fields!", "danger")
    return render_template("contacts.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "")
        
        if not all([name, email, password]):
            flash("All fields are required!", "danger")
            return render_template("register.html")
        
        if len(password) < 6:
            flash("Password must be at least 6 characters!", "danger")
            return render_template("register.html")
        
        db = get_db_connection()
        cursor = db.cursor()
        
        try:
            cursor.execute("SELECT * FROM users WHERE email=?", (email,))
            if cursor.fetchone():
                flash("Email already registered!", "danger")
                return render_template("register.html")
            
            hashed_password = generate_password_hash(password)
            cursor.execute(
                "INSERT INTO users (name, email, password, phone, role) VALUES (?, ?, ?, ?, ?)",
                (name, email, hashed_password, phone, 'staff')
            )
            db.commit()
            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()
    
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        
        if not email or not password:
            flash("Please enter email and password!", "danger")
            return render_template("login.html")
        
        db = get_db_connection()
        cursor = db.cursor()
        
        try:
            cursor.execute("SELECT * FROM users WHERE email=?", (email,))
            user = cursor.fetchone()
            
            if user and check_password_hash(user["password"], password):
                session["user"] = user["name"]
                session["user_id"] = user["id"]
                session["role"] = user["role"]
                flash(f"Welcome back, {user['name']}!", "success")
                return redirect(url_for("dashboard"))
            else:
                flash("Invalid email or password!", "danger")
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()
    
    return render_template("login.html")

@app.route("/menu/qr-code")
def menu_qr_code():
    menu_url = get_customer_menu_url()
    qr_image = qrcode.make(menu_url)
    image_buffer = BytesIO()
    qr_image.save(image_buffer, format="PNG")
    image_buffer.seek(0)
    return send_file(image_buffer, mimetype="image/png", max_age=300)

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully!", "info")
    return redirect(url_for("home"))

# ==================== DASHBOARD ====================

@app.route("/spin-wheel", methods=["POST"])
@login_required
def spin_wheel():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False, "message": "Please log in to claim a reward."}), 401

    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("""
            SELECT id, reward_name, reward_code
            FROM customer_rewards
            WHERE user_id = ?
            AND status = 'active'
            AND date(created_at) = date('now')
            ORDER BY created_at DESC LIMIT 1
        """, (user_id,))
        existing = cursor.fetchone()
        if existing:
            return jsonify({
                "success": False,
                "message": "You already claimed your reward for today.",
                "reward": existing["reward_name"],
                "coupon_code": existing["reward_code"]
            })

        rewards = ["Free Coffee", "Free Tea", "Free Dessert", "Buy 1 Get 1", "10% Off", "Free Muffin"]
        reward_name = random.choice(rewards)
        reward_code = f"CAF-{datetime.now().strftime('%d%m%Y')}-{user_id}-{random.randint(100, 999)}"
        expires_at = (date.today() + timedelta(days=7)).strftime("%Y-%m-%d")

        cursor.execute(
            "INSERT INTO customer_rewards (user_id, reward_name, reward_code, reward_type, status, expires_at) VALUES (?, ?, ?, 'coupon', 'active', ?)",
            (user_id, reward_name, reward_code, expires_at)
        )
        db.commit()
        return jsonify({
            "success": True,
            "reward": reward_name,
            "coupon_code": reward_code,
            "message": f"Coupon unlocked: {reward_name}"
        })
    except Exception as e:
        return jsonify({"success": False, "message": f"Could not save reward: {str(e)}"}), 500
    finally:
        cursor.close()
        db.close()


@app.route("/loyalty-status")
@login_required
def loyalty_status():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False, "coupon": None})

    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("""
            SELECT reward_name, reward_code, status
            FROM customer_rewards
            WHERE user_id = ?
            AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """, (user_id,))
        reward = cursor.fetchone()
        if reward:
            return jsonify({"success": True, "coupon": reward["reward_name"], "code": reward["reward_code"]})
        return jsonify({"success": True, "coupon": None})
    finally:
        cursor.close()
        db.close()


@app.route("/reward/redeem/<int:reward_id>", methods=["POST"])
@login_required
def redeem_reward(reward_id):
    user_id = session.get("user_id")
    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT * FROM customer_rewards WHERE id=? AND user_id=?", (reward_id, user_id))
        reward = cursor.fetchone()
        if not reward:
            flash("Reward not found.", "danger")
            return redirect(url_for("dashboard"))

        if reward["status"] != "active":
            flash("This coupon has already been redeemed or is no longer active.", "warning")
            return redirect(url_for("dashboard"))

        cursor.execute(
            "UPDATE customer_rewards SET status='redeemed', redeemed_at=CURRENT_TIMESTAMP WHERE id=?",
            (reward_id,)
        )
        db.commit()
        flash(f"Coupon redeemed successfully: {reward['reward_name']}", "success")
        return redirect(url_for("dashboard"))
    except Exception as e:
        flash(f"Error redeeming reward: {str(e)}", "danger")
        return redirect(url_for("dashboard"))
    finally:
        cursor.close()
        db.close()


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        # Get statistics
        cursor.execute("SELECT COUNT(*) as count FROM orders WHERE DATE(order_date) = date('now')")
        result = cursor.fetchone()
        today_orders = result["count"] if result else 0
        
        cursor.execute("SELECT COALESCE(SUM(total_amount), 0) as total FROM orders WHERE DATE(order_date) = date('now')")
        result = cursor.fetchone()
        today_revenue = result["total"] if result else 0
        
        cursor.execute("SELECT COUNT(*) as count FROM customers")
        result = cursor.fetchone()
        total_customers = result["count"] if result else 0
        
        cursor.execute("SELECT COUNT(*) as count FROM menu WHERE status='available'")
        result = cursor.fetchone()
        menu_items = result["count"] if result else 0
        
        cursor.execute("""
            SELECT o.id, c.name as customer_name, o.order_status, o.total_amount, o.order_date
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            ORDER BY o.created_at DESC LIMIT 10
        """)
        recent_orders = cursor.fetchall()

        cursor.execute("""
            SELECT id, reward_name, reward_code, status, created_at, expires_at, redeemed_at
            FROM customer_rewards
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 5
        """, (session.get("user_id"),))
        loyalty_rewards = cursor.fetchall()
        
        dashboard_data = {
            "today_orders": today_orders,
            "today_revenue": f"{today_revenue:.2f}",
            "total_customers": total_customers,
            "menu_items": menu_items,
            "recent_orders": recent_orders,
            "loyalty_rewards": loyalty_rewards
        }
        
        return render_template("dashboard.html", data=dashboard_data)
    except Exception as e:
        flash(f"Error loading dashboard: {str(e)}", "danger")
        return render_template("dashboard.html", data={})
    finally:
        cursor.close()
        db.close()

# ==================== MENU MANAGEMENT ====================

@app.route("/menu")
def menu():
    db = get_db_connection()
    cursor = db.cursor()
    
    category = request.args.get("category", "")
    scan_search = request.args.get("scan", "").strip()
    
    try:
        if scan_search:
            search = f"%{scan_search}%"
            cursor.execute("""
                SELECT * FROM menu
                WHERE CAST(id AS TEXT) = ? OR name LIKE ? OR category LIKE ? OR description LIKE ?
                ORDER BY category, name
            """, (scan_search, search, search, search))
        elif category:
            cursor.execute("SELECT * FROM menu WHERE category=? ORDER BY category", (category,))
        else:
            cursor.execute("SELECT * FROM menu ORDER BY category")
        
        menu_items = cursor.fetchall()
        
        cursor.execute("SELECT DISTINCT category FROM menu")
        categories = [row["category"] for row in cursor.fetchall()]
        
        return render_template(
            "menu.html",
            items=menu_items,
            categories=categories,
            selected_category=category,
            scan_search=scan_search
        )
    finally:
        cursor.close()
        db.close()

@app.route("/menu/add", methods=["GET", "POST"])
@login_required
def add_menu():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        price = request.form.get("price", "0")
        
        if not all([name, category, price]):
            flash("All fields are required!", "danger")
            return redirect(url_for("add_menu"))
        
        db = get_db_connection()
        cursor = db.cursor()
        
        try:
            cursor.execute(
                "INSERT INTO menu (name, category, description, price) VALUES (?, ?, ?, ?)",
                (name, category, description, float(price))
            )
            db.commit()
            flash("Menu item added successfully!", "success")
            return redirect(url_for("menu"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()
    
    return render_template("menu_form.html", item=None)

@app.route("/menu/edit/<int:menu_id>", methods=["GET", "POST"])
@login_required
def edit_menu(menu_id):
    db = get_db_connection()
    cursor = db.cursor()
    
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        price = request.form.get("price", "0")
        status = request.form.get("status", "available")
        
        try:
            cursor.execute(
                "UPDATE menu SET name=?, category=?, description=?, price=?, status=? WHERE id=?",
                (name, category, description, float(price), status, menu_id)
            )
            db.commit()
            flash("Menu item updated successfully!", "success")
            return redirect(url_for("menu"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
            return redirect(url_for("edit_menu", menu_id=menu_id))
        finally:
            cursor.close()
            db.close()
    
    try:
        cursor.execute("SELECT * FROM menu WHERE id=?", (menu_id,))
        item = cursor.fetchone()
        return render_template("menu_form.html", item=item)
    finally:
        cursor.close()
        db.close()

@app.route("/menu/delete/<int:menu_id>")
@login_required
def delete_menu(menu_id):
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("DELETE FROM menu WHERE id=?", (menu_id,))
        db.commit()
        flash("Menu item deleted successfully!", "success")
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()
    
    return redirect(url_for("menu"))

# ==================== CUSTOMERS ====================

@app.route("/customers")
@login_required
def customers():
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            SELECT id, name, email, phone, loyalty_points, total_spent
            FROM customers ORDER BY created_at DESC
        """)
        customer_list = cursor.fetchall()
        return render_template("customers.html", customers=customer_list)
    finally:
        cursor.close()
        db.close()

@app.route("/customer/add", methods=["GET", "POST"])
@login_required
def add_customer():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        
        if not name:
            flash("Customer name is required!", "danger")
            return redirect(url_for("add_customer"))
        
        db = get_db_connection()
        cursor = db.cursor()
        
        try:
            cursor.execute(
                "INSERT INTO customers (name, email, phone) VALUES (?, ?, ?)",
                (name, email, phone)
            )
            db.commit()
            flash("Customer added successfully!", "success")
            return redirect(url_for("customers"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()
    
    return render_template("customers.html", action="add")

# ==================== ORDERS ====================

@app.route("/orders")
@login_required
def orders():
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            SELECT o.id, c.name as customer_name, o.order_date, o.total_amount, o.order_status, o.table_number, o.payment_status
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            ORDER BY o.created_at DESC
        """)
        order_list = cursor.fetchall()
        return render_template("orders.html", orders=order_list)
    finally:
        cursor.close()
        db.close()

@app.route("/order/new", methods=["GET", "POST"])
@login_required
def new_order():
    if request.method == "POST":
        customer_id = request.form.get("customer_id")
        table_number = request.form.get("table_number")

        items = request.form.getlist("item_id")
        quantities = request.form.getlist("quantity")
        notes = request.form.get("notes", "").strip()
        line_items = []

        if customer_id:
            try:
                customer_id = int(customer_id)
            except ValueError:
                flash("Please select a valid customer.", "danger")
                return redirect(url_for("new_order"))
        else:
            customer_id = None

        if table_number:
            try:
                table_number = int(table_number)
            except ValueError:
                flash("Please enter a valid table number.", "danger")
                return redirect(url_for("new_order"))
        else:
            table_number = None

        if len(items) != len(quantities):
            flash("Order items and quantities do not match.", "danger")
            return redirect(url_for("new_order"))

        for item_id, quantity in zip(items, quantities):
            if not item_id and not quantity:
                continue
            if not item_id or not quantity:
                flash("Select a menu item and enter its quantity.", "danger")
                return redirect(url_for("new_order"))
            try:
                menu_id = int(item_id)
                item_quantity = int(quantity)
            except ValueError:
                flash("Menu item and quantity must be valid numbers.", "danger")
                return redirect(url_for("new_order"))
            if item_quantity < 1:
                flash("Item quantities must be at least one.", "danger")
                return redirect(url_for("new_order"))
            line_items.append((menu_id, item_quantity))

        if not line_items:
            flash("Add at least one menu item to the order.", "danger")
            return redirect(url_for("new_order"))

        db = get_db_connection()
        cursor = db.cursor()
        try:
            if customer_id is not None:
                cursor.execute("SELECT 1 FROM customers WHERE id=?", (customer_id,))
                if not cursor.fetchone():
                    raise ValueError("Selected customer does not exist.")

            cursor.execute(
                "INSERT INTO orders (customer_id, order_date, order_time, table_number, notes, order_status) VALUES (?, ?, ?, ?, ?, ?)",
                (customer_id, datetime.now().strftime("%Y-%m-%d"), datetime.now().strftime("%H:%M:%S"), table_number, notes, "new")
            )
            order_id = cursor.lastrowid

            total = 0
            for menu_id, quantity in line_items:
                cursor.execute("SELECT price FROM menu WHERE id=? AND status='available'", (menu_id,))
                menu = cursor.fetchone()
                if not menu:
                    raise ValueError("A selected menu item is unavailable.")
                subtotal = float(menu["price"]) * quantity
                cursor.execute(
                    "INSERT INTO order_items (order_id, menu_id, quantity, price, subtotal) VALUES (?, ?, ?, ?, ?)",
                    (order_id, menu_id, quantity, menu["price"], subtotal)
                )
                total += subtotal

            cursor.execute("UPDATE orders SET total_amount=? WHERE id=?", (total, order_id))
            db.commit()
            flash("Order created successfully!", "success")
            return redirect(url_for("orders"))
        except Exception as e:
            db.rollback()
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()

    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT id, name FROM customers")
        customers_list = cursor.fetchall()
        cursor.execute("SELECT id, name, price, category FROM menu WHERE status='available'")
        menu_items = cursor.fetchall()
        return render_template("orders_form.html", customers=customers_list, menu_items=menu_items)
    finally:
        cursor.close()
        db.close()

@app.route("/order/<int:order_id>")
@login_required
def view_order(order_id):
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            SELECT o.*, c.name as customer_name, c.phone, c.email
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            WHERE o.id=?
        """, (order_id,))
        order = cursor.fetchone()
        
        cursor.execute("""
            SELECT oi.*, m.name FROM order_items oi
            JOIN menu m ON oi.menu_id = m.id
            WHERE oi.order_id=?
        """, (order_id,))
        items = cursor.fetchall()
        
        return render_template("orders.html", order=order, order_items=items)
    finally:
        cursor.close()
        db.close()

# ==================== INVENTORY ====================

@app.route("/inventory")
@login_required
def inventory():
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("SELECT * FROM inventory ORDER BY item_name")
        raw_items = cursor.fetchall()
        items = []
        for item in raw_items:
            item_data = dict(item)
            expiry_date = item_data.get("date_of_expiry")
            item_data["expiry_status"] = "N/A"
            item_data["days_to_expiry"] = None

            if expiry_date:
                try:
                    expiry_value = datetime.strptime(expiry_date, "%Y-%m-%d").date()
                    days_to_expiry = (expiry_value - date.today()).days
                    item_data["days_to_expiry"] = days_to_expiry

                    if days_to_expiry < 0:
                        item_data["expiry_status"] = "Expired"
                    elif days_to_expiry <= 30:
                        item_data["expiry_status"] = "Expiring Soon"
                    else:
                        item_data["expiry_status"] = "Fresh"
                except ValueError:
                    item_data["expiry_status"] = "Invalid Date"

            items.append(item_data)

        return render_template("inventory.html", items=items)
    finally:
        cursor.close()
        db.close()

@app.route("/inventory/add", methods=["GET", "POST"])
@login_required
def add_inventory():
    if request.method == "POST":
        item_name = request.form.get("item_name", "").strip()
        category = request.form.get("category", "").strip()
        quantity = request.form.get("quantity", "0")
        unit = request.form.get("unit", "").strip()
        min_quantity = request.form.get("min_quantity", "0")
        cost_price = request.form.get("cost_price", "0")
        supplier = request.form.get("supplier", "").strip()
        date_of_manufacture = request.form.get("date_of_manufacture")
        date_of_expiry = request.form.get("date_of_expiry")

        if not item_name or not quantity:
            flash("Item name and quantity required!", "danger")
            return redirect(url_for("add_inventory"))

        try:
            quantity_value = int(quantity)
            min_quantity_value = int(min_quantity or "0")
            cost_price_value = float(cost_price or "0")
        except (TypeError, ValueError):
            flash("Quantity and cost price must be valid numbers!", "danger")
            return redirect(url_for("add_inventory"))

        if quantity_value < 0 or min_quantity_value < 0 or cost_price_value < 0:
            flash("Quantity, minimum quantity, and cost price cannot be negative!", "danger")
            return redirect(url_for("add_inventory"))
        if not math.isfinite(cost_price_value):
            flash("Cost price must be a finite number!", "danger")
            return redirect(url_for("add_inventory"))

        if date_of_manufacture:
            try:
                date.fromisoformat(date_of_manufacture)
            except ValueError:
                flash("Enter a valid manufacture date!", "danger")
                return redirect(url_for("add_inventory"))
        if date_of_expiry:
            try:
                date.fromisoformat(date_of_expiry)
            except ValueError:
                flash("Enter a valid expiry date!", "danger")
                return redirect(url_for("add_inventory"))

        db = get_db_connection()
        cursor = db.cursor()

        try:
            cursor.execute(
                "INSERT INTO inventory (item_name, category, quantity, unit, min_quantity, cost_price, supplier, date_of_manufacture, date_of_expiry) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (item_name, category, quantity_value, unit, min_quantity_value, cost_price_value, supplier, date_of_manufacture or None, date_of_expiry or None)
            )
            db.commit()
            flash("Inventory item added successfully!", "success")
            return redirect(url_for("inventory"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()
    
    return render_template("inventory.html", action="add")

# ==================== RESERVATIONS ====================

@app.route("/reservations")
@login_required
def reservations():
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            SELECT r.*, c.name as customer_name, c.phone, c.email
            FROM reservations r
            LEFT JOIN customers c ON r.customer_id = c.id
            WHERE r.status='confirmed' OR r.reservation_date >= date('now')
            ORDER BY r.reservation_date DESC, r.reservation_time DESC
        """)
        reservation_list = cursor.fetchall()
        return render_template("reservations.html", reservations=reservation_list)
    finally:
        cursor.close()
        db.close()

@app.route("/reservation/add", methods=["GET", "POST"])
@login_required
def add_reservation():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        reservation_date = request.form.get("reservation_date")
        reservation_time = request.form.get("reservation_time")
        party_size = request.form.get("party_size", "1")
        table_number = request.form.get("table_number")
        special_requests = request.form.get("special_requests", "").strip()
        
        if not all([name, reservation_date, reservation_time, party_size]):
            flash("Please fill all required fields!", "danger")
            return redirect(url_for("add_reservation"))
        
        db = get_db_connection()
        cursor = db.cursor()
        
        try:
            cursor.execute(
                "INSERT INTO reservations (name, email, phone, reservation_date, reservation_time, party_size, table_number, special_requests, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (name, email, phone, reservation_date, reservation_time, int(party_size), table_number, special_requests, "confirmed")
            )
            db.commit()
            flash("Reservation added successfully!", "success")
            return redirect(url_for("reservations"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()
    
    return render_template("reservations.html", action="add")

# ==================== BILLING ====================

@app.route("/billing")
@login_required
def billing():
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            SELECT b.*, o.order_date, c.name as customer_name FROM billing b
            JOIN orders o ON b.order_id = o.id
            LEFT JOIN customers c ON o.customer_id = c.id
            ORDER BY b.payment_date DESC
        """)
        bills = cursor.fetchall()
        return render_template("billing_new.html", bills=bills)
    finally:
        cursor.close()
        db.close()

@app.route("/billing/create/<int:order_id>", methods=["GET", "POST"])
@login_required
def create_bill(order_id):
    # Handle POST (create bill) with its own DB connection
    if request.method == "POST":
        payment_method = request.form.get("payment_method", "cash")
        discount_type = request.form.get("discount_type", "fixed")
        try:
            tax_percentage = float(request.form.get("tax_rate", "5.00"))
            service_charge_percentage = float(request.form.get("service_charge", "0.00"))
            discount_value = float(request.form.get("discount", "0.00"))
            tip = float(request.form.get("tip", "0.00"))
            split_cash = float(request.form.get("split_cash", "0.00")) if payment_method == "split" else 0.0
            split_card = float(request.form.get("split_card", "0.00")) if payment_method == "split" else 0.0
        except (TypeError, ValueError):
            flash("Enter valid numeric values for the bill amounts and rates.", "danger")
            return redirect(url_for("create_bill", order_id=order_id))

        numeric_values = [tax_percentage, service_charge_percentage, discount_value, tip, split_cash, split_card]
        if not all(math.isfinite(value) for value in numeric_values):
            flash("Bill amounts and rates must be finite numbers.", "danger")
            return redirect(url_for("create_bill", order_id=order_id))
        if not 0 <= tax_percentage <= 100 or not 0 <= service_charge_percentage <= 50:
            flash("Tax must be between 0 and 100%, and service charge between 0 and 50%.", "danger")
            return redirect(url_for("create_bill", order_id=order_id))
        if discount_value < 0 or tip < 0 or split_cash < 0 or split_card < 0:
            flash("Discount, tip, and split payment amounts cannot be negative.", "danger")
            return redirect(url_for("create_bill", order_id=order_id))
        if discount_type not in {"fixed", "percentage"}:
            flash("Select a valid discount type.", "danger")
            return redirect(url_for("create_bill", order_id=order_id))
        if payment_method not in {"cash", "card", "online", "upi", "split"}:
            flash("Select a valid payment method.", "danger")
            return redirect(url_for("create_bill", order_id=order_id))

        db = get_db_connection()
        cursor = db.cursor()
        tax_rate = tax_percentage / 100
        service_charge_rate = service_charge_percentage / 100

        if payment_method == "split":
            payment_method = f"split (Cash: ₹{split_cash:.2f}, Card: ₹{split_card:.2f})"

        try:
            cursor.execute("SELECT total_amount FROM orders WHERE id=?", (order_id,))
            order = cursor.fetchone()

            if not order:
                flash("Order not found.", "danger")
                return redirect(url_for("orders"))

            subtotal = float(order["total_amount"] or 0)
            service_charge = subtotal * service_charge_rate
            taxable_amount = subtotal + service_charge
            tax_amount = taxable_amount * tax_rate

            if discount_type == "percentage":
                discount_amount = (taxable_amount + tax_amount) * (discount_value / 100)
            else:
                discount_amount = discount_value

            total_amount = taxable_amount + tax_amount - discount_amount + tip

            if total_amount < 0:
                flash("Error: Total amount cannot be negative after discount!", "danger")
                return redirect(url_for("create_bill", order_id=order_id))

            if payment_method.startswith("split") and abs((split_cash + split_card) - total_amount) > 0.01:
                flash("Split payment amounts must equal the bill total.", "danger")
                return redirect(url_for("create_bill", order_id=order_id))

            cursor.execute(
                "INSERT INTO billing (order_id, subtotal, service_charge, tax_amount, discount_amount, tip_amount, total_amount, payment_method) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (order_id, subtotal, service_charge, tax_amount, discount_amount, tip, total_amount, payment_method)
            )
            cursor.execute("UPDATE orders SET payment_status='paid' WHERE id=?", (order_id,))
            db.commit()
            flash("Bill created successfully!", "success")
            return redirect(url_for("billing"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            cursor.close()
            db.close()

    # GET: load order details for bill creation
    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("""
            SELECT o.id, o.total_amount, c.name as customer_name FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            WHERE o.id=?
        """, (order_id,))
        order = cursor.fetchone()
        if not order:
            flash("Order not found.", "danger")
            return redirect(url_for("orders"))
        return render_template("billing_new.html", order=order, action="create")
    finally:
        cursor.close()
        db.close()

# ==================== REPORTS ====================

@app.route("/reports")
@login_required
def reports():
    db = get_db_connection()
    cursor = db.cursor()
    
    date_from = request.args.get("date_from", (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
    date_to = request.args.get("date_to", datetime.now().strftime("%Y-%m-%d"))
    
    try:
        # Total Revenue
        cursor.execute("""
            SELECT SUM(total_amount) as total_revenue FROM orders
            WHERE order_date BETWEEN ? AND ?
        """, (date_from, date_to))
        revenue = cursor.fetchone()["total_revenue"] or 0
        
        # Total Orders
        cursor.execute("""
            SELECT COUNT(*) as total_orders FROM orders
            WHERE order_date BETWEEN ? AND ?
        """, (date_from, date_to))
        total_orders = cursor.fetchone()["total_orders"]
        
        # Total Customers
        cursor.execute("""
            SELECT COUNT(*) as total_customers FROM customers
            WHERE DATE(created_at) BETWEEN ? AND ?
        """, (date_from, date_to))
        total_customers = cursor.fetchone()["total_customers"]
        
        # Average Order Value
        avg_order = revenue / total_orders if total_orders > 0 else 0
        
        # Category-wise Sales
        cursor.execute("""
            SELECT m.category, COUNT(oi.id) as item_count, SUM(oi.subtotal) as total_sales
            FROM order_items oi
            JOIN menu m ON oi.menu_id = m.id
            JOIN orders o ON oi.order_id = o.id
            WHERE o.order_date BETWEEN ? AND ?
            GROUP BY m.category
        """, (date_from, date_to))
        category_sales = cursor.fetchall()
        
        report_data = {
            "total_revenue": f"{revenue:.2f}",
            "total_orders": total_orders,
            "total_customers": total_customers,
            "average_order_value": f"{avg_order:.2f}",
            "category_sales": category_sales,
            "date_from": date_from,
            "date_to": date_to
        }
        
        return render_template("reports.html", data=report_data)
    finally:
        cursor.close()
        db.close()

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404

@app.errorhandler(500)
def server_error(error):
    return render_template("500.html"), 500

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(e):
    return render_template('500.html'), 500

if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000)