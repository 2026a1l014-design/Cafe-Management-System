import sqlite3
from datetime import datetime

try:
    connection = sqlite3.connect('cafe_management.db')

    cursor = connection.cursor()

    # Users Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL,
            phone VARCHAR(20),
            role VARCHAR(10) DEFAULT 'staff',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Menu Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            category VARCHAR(50) NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            status VARCHAR(15) DEFAULT 'available',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Customers Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100),
            phone VARCHAR(20),
            loyalty_points INT DEFAULT 0,
            total_spent REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Orders Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INT,
            order_date DATE NOT NULL,
            order_time TIME NOT NULL,
            total_amount REAL,
            payment_status VARCHAR(10) DEFAULT 'pending',
            order_status VARCHAR(10) DEFAULT 'new',
            table_number INT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
    """)

    # Order Items Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INT NOT NULL,
            menu_id INT NOT NULL,
            quantity INT NOT NULL,
            price REAL NOT NULL,
            subtotal REAL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (menu_id) REFERENCES menu(id)
        );
    """)

    # Inventory Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name VARCHAR(100) NOT NULL,
            category VARCHAR(50),
            quantity INT NOT NULL,
            unit VARCHAR(20),
            min_quantity INT,
            cost_price REAL,
            supplier VARCHAR(100),
            date_of_manufacture DATE,
            date_of_expiry DATE,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cursor.execute("PRAGMA table_info(inventory)")
    inventory_columns = [row[1] for row in cursor.fetchall()]
    if "date_of_manufacture" not in inventory_columns:
        cursor.execute("ALTER TABLE inventory ADD COLUMN date_of_manufacture DATE")
    if "date_of_expiry" not in inventory_columns:
        cursor.execute("ALTER TABLE inventory ADD COLUMN date_of_expiry DATE")

    # Customer Rewards / Loyalty Table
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
    reward_columns = [row[1] for row in cursor.fetchall()]
    if "expires_at" not in reward_columns:
        cursor.execute("ALTER TABLE customer_rewards ADD COLUMN expires_at DATE")
    if "redeemed_at" not in reward_columns:
        cursor.execute("ALTER TABLE customer_rewards ADD COLUMN redeemed_at TIMESTAMP")

    # Reservations Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INT,
            name VARCHAR(100),
            email VARCHAR(100),
            phone VARCHAR(20),
            reservation_date DATE NOT NULL,
            reservation_time TIME NOT NULL,
            party_size INT NOT NULL,
            table_number INT,
            special_requests TEXT,
            status VARCHAR(10) DEFAULT 'confirmed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
    """)

    # Billing Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS billing (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INT NOT NULL,
            subtotal REAL,
            service_charge REAL DEFAULT 0,
            tax_amount REAL,
            discount_amount REAL DEFAULT 0,
            tip_amount REAL DEFAULT 0,
            total_amount REAL,
            payment_method VARCHAR(50) DEFAULT 'cash',
            payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        );
    """)

    # Ensure existing billing tables are migrated safely
    cursor.execute("PRAGMA table_info(billing)")
    existing_columns = [row[1] for row in cursor.fetchall()]
    if "service_charge" not in existing_columns:
        cursor.execute("ALTER TABLE billing ADD COLUMN service_charge REAL DEFAULT 0")
    if "tip_amount" not in existing_columns:
        cursor.execute("ALTER TABLE billing ADD COLUMN tip_amount REAL DEFAULT 0")

    # Staff/Employee Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            phone VARCHAR(20),
            position VARCHAR(50),
            salary REAL,
            date_joined DATE,
            status VARCHAR(10) DEFAULT 'active'
        );
    """)

    # Daily Reports Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date DATE NOT NULL UNIQUE,
            total_orders INT DEFAULT 0,
            total_revenue REAL DEFAULT 0,
            total_customers INT DEFAULT 0,
            avg_order_value REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    print("✅ Database and tables created successfully!")
    connection.commit()
    cursor.close()
    connection.close()
except Exception as e:
    print(f"Error: {e}")

# Insert default admin user
try:
    from werkzeug.security import generate_password_hash
    conn = sqlite3.connect('cafe_management.db')
    cur = conn.cursor()
    hashed_password = generate_password_hash('admin123')
    cur.execute("INSERT OR IGNORE INTO users (name, email, password, role) VALUES (?, ?, ?, ?)", 
                ('Admin', 'admin@cafe.com', hashed_password, 'admin'))
    conn.commit()
    conn.close()
    print("✅ Default admin user created: admin@cafe.com / admin123")
except Exception as e:
    print(f"Error creating default user: {e}")