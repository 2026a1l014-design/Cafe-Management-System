# Cafe Management System

A comprehensive web-based Cafe Management System built with Flask and MySQL. This application helps cafe and restaurant owners manage their operations efficiently, including orders, menu items, customers, inventory, reservations, billing, and detailed analytics.

## Features

### Core Features
- **User Authentication** - Secure login and registration system
- **Order Management** - Create, track, and manage customer orders
- **Menu Management** - Manage menu items, categories, pricing, and availability
- **Customer Management** - Track customer information and loyalty points
- **Customer Menu QR Code** - Customers can scan the QR code on the login page to open the public menu without logging in
- **Inventory Management** - Monitor stock levels, suppliers, and costs
- **Reservations** - Handle table bookings and special requests
- **Billing System** - Generate bills with tax calculations and discounts
- **Reports & Analytics** - Comprehensive business intelligence and performance metrics

### Advanced Features
- Role-based access control (Admin, Staff, Manager)
- Real-time dashboard with key metrics
- Category-wise sales analytics
- Daily revenue tracking
- Customer loyalty program
- Employee management
- Payment methods tracking (Cash, Card, Online, UPI)

## System Requirements

- Python 3.7+
- MySQL 5.7+
- Flask 2.3.2
- mysql-connector-python 8.0.33

## Installation & Setup

### 1. Prerequisites
Ensure MySQL server is installed and running on your system.

### 2. Clone/Extract Project
```bash
cd c:\Users\Amit\Desktop\Project
```

### 3. Create Virtual Environment
```bash
# Using Python venv
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure Database
Edit `create_db.py` and update MySQL credentials if needed:
```python
connection = mysql.connector.connect(
    host="localhost",
    user="root",
    password="your_password",  # Change this
    autocommit=True
)
```

### 6. Create Database
Run the database creation script:
```bash
python create_db.py
```

You should see: `✅ Database and tables created successfully!`

### 7. Run the Application
```bash
python app.py
```

The application listens on port `5000` on your computer's network interfaces. Open `http://localhost:5000` on the computer. To scan the customer menu QR code with a phone:

1. Connect the phone and computer to the same Wi-Fi network.
2. Open the login page on the computer and scan its menu QR code with the phone's camera.
3. If Windows Firewall asks, allow Python on **Private networks**.

The QR code detects the computer's LAN IP automatically. Find the Wi-Fi IPv4 address with `ipconfig`. If your computer has multiple network adapters and the QR code uses the wrong address, set `CAFE_LAN_IP` before starting the app:

```powershell
$env:CAFE_LAN_IP = "192.168.1.23"
python app.py
```

## Database Schema

### Tables Created
1. **users** - User accounts for staff/admin
2. **menu** - Restaurant menu items
3. **customers** - Customer information
4. **orders** - Customer orders
5. **order_items** - Individual items in orders
6. **inventory** - Stock management
7. **reservations** - Table bookings
8. **billing** - Bill records
9. **employees** - Staff information
10. **daily_reports** - Daily business metrics

## User Roles

- **Admin** - Full access to all features
- **Manager** - Can manage orders, inventory, and view reports
- **Staff** - Limited access to take orders and manage customers

## File Structure

```
Project/
├── app.py                    # Main Flask application
├── create_db.py             # Database initialization
├── requirements.txt         # Python dependencies
├── templates/               # HTML templates
│   ├── base.html           # Base template
│   ├── home.html           # Home page
│   ├── login.html          # Login page
│   ├── register.html       # Registration page
│   ├── dashboard.html      # Dashboard
│   ├── menu.html           # Menu listing
│   ├── menu_form.html      # Add/Edit menu items
│   ├── orders.html         # Orders listing
│   ├── orders_form.html    # Create order
│   ├── customers.html      # Customers listing
│   ├── inventory.html      # Inventory management
│   ├── reservations.html   # Reservations
│   ├── billing.html        # Billing
│   ├── reports.html        # Analytics & reports
│   ├── about.html          # About page
│   ├── contact.html        # Contact page
│   ├── 404.html            # Error page
│   └── 500.html            # Server error page
└── statics/                 # Static files
    └── images/
        └── base.css         # Bootstrap + custom CSS
```

## Key Routes

### Public Routes
- `/` - Home page
- `/about` - About page
- `/contact` - Contact page
- `/register` - User registration
- `/login` - User login

### Protected Routes (Login Required)
- `/dashboard` - Main dashboard with metrics
- `/menu` - View all menu items
- `/menu/add` - Add new menu item
- `/menu/edit/<id>` - Edit menu item
- `/orders` - View all orders
- `/order/new` - Create new order
- `/customers` - Customer list
- `/customer/add` - Add new customer
- `/inventory` - Stock management
- `/inventory/add` - Add inventory item
- `/reservations` - Table reservations
- `/reservation/add` - Create reservation
- `/billing` - Bill management
- `/reports` - Business reports

## Usage Examples

### Creating a New Order
1. Login to your account
2. Go to Dashboard → Orders → New Order
3. Select customer (or leave blank for walk-in)
4. Add menu items and quantities
5. Click "Place Order"

### Managing Inventory
1. Go to Dashboard → Inventory
2. Click "Add Item" to add new stock
3. Track quantity and minimum levels
4. Monitor inventory warnings (highlighted in yellow)

### Viewing Reports
1. Go to Reports page
2. Select date range
3. View revenue, orders, and category-wise sales
4. Export data for further analysis

## Configuration

### Modify Settings
Edit `app.py` to configure:
- Secret key: `app.secret_key = "your_secret_key"`
- Database connection details
- Tax rate (currently 5%)
- Flask debug mode

### Customize Theme
Edit `statics/images/base.css` to change:
- Primary color: `--primary: #8B4513`
- Secondary color: `--secondary: #D2691E`
- Custom fonts and styles

## Troubleshooting

### Database Connection Error
```
Error: Can't connect to MySQL server
```
**Solution:** Ensure MySQL is running and credentials in `create_db.py` are correct.

### Port Already in Use
```
Address already in use
```
**Solution:** Change the port in app.py and access it as `http://<computer-LAN-IP>:<port>` from the phone:
```python
app.run(debug=False, host="0.0.0.0", port=5001)
```

### Module Not Found
```
ModuleNotFoundError: No module named 'flask'
```
**Solution:** Install dependencies:
```bash
pip install -r requirements.txt
```

## Security Considerations

1. **Password Hashing** - Passwords are hashed using werkzeug.security
2. **Session Management** - Sessions expire on logout
3. **SQL Injection Prevention** - Using parameterized queries
4. **CSRF Protection** - Implement additional CSRF tokens as needed

## Future Enhancements

- Email notifications for orders and reservations
- Multi-location support
- Mobile app integration
- Advanced analytics and dashboards
- Integration with payment gateways
- Inventory automatic reordering
- Customer feedback system
- Staff performance metrics

## Support & Contact

For issues or feature requests, please contact: support@cafemgr.com

## License

This project is created for educational purposes.

## Author

Created for Major Project - Diploma CSE Program

---

**Version:** 1.0.0  
**Last Updated:** December 2026  
**Status:** Production Ready