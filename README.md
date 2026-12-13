# Logistics & Delivery Management System (MySQL vs. Back4App)

A comparative database project implementing a logistics and delivery management system across **MySQL** (relational SQL) and **Back4App / Parse** (Backend-as-a-Service), complete with a Python CLI application, a MySQL-to-Back4App migration tool, and Back4App Cloud Functions.

---

## 📋 Table of Contents

1. [MySQL Setup](#1-mysql-setup)
2. [Back4App Setup](#2-back4app-setup)
3. [Running the Console Application](#3-running-the-console-application)
4. [Data Migration (MySQL → Back4App)](#4-data-migration-mysql--back4app)
5. [Project Structure](#5-project-structure)
6. [Troubleshooting](#6-troubleshooting)

---

## 1. MySQL Setup

### Prerequisites

- MySQL Server 8.0+ or 5.7+
- Python 3.8+
- MySQL Workbench (optional)

### Create & Seed the Database

```bash
mysql -u root -p < mysql/01_create_database.sql
mysql -u root -p < mysql/02_insert_test_data.sql
```

Verify installation:

```sql
USE logistics_system;
SELECT COUNT(*) FROM orders;    -- Expected: 12
SELECT COUNT(*) FROM couriers;  -- Expected: 10
```

Run analytical business queries:

```bash
mysql -u root -p logistics_system < mysql/03_business_queries.sql
```

---

## 2. Back4App Setup

### Create App & Retrieve API Keys

1. Sign up or log in at [back4app.com](https://www.back4app.com/).
2. Create a new **Backend as a Service** app (e.g., `LogisticsSystem`).
3. Go to **App Settings → Security & Keys** and copy your **Application ID** and **REST API Key**.

### Database Classes

Create the Parse classes in dependency order:
`Warehouse`, `Vehicle`, `Courier` (Pointers to `Vehicle`, `Warehouse`), `Product`, `Order` (Pointers to `Warehouse`, `Courier`), `OrderItem` (Pointers to `Order`, `Product`), `Route`, `RouteOrder`, `TrackingEvent`, and `PricingRule`.

### Deploy Cloud Functions

In **Cloud Code → Functions**, deploy the 4 functions from `back4app/cloud_functions/`:

- `getActiveOrders.js` — fetches active orders with courier and warehouse relations.
- `getCourierStats.js` — aggregates total orders, delivered count, and average delivery cost per courier.
- `calculateDeliveryCost.js` — computes delivery pricing from `PricingRule` based on distance, weight, volume, and priority.
- `createOrderWithTracking.js` — creates an `Order` and initial `TrackingEvent` atomically.

Test via REST API:

```bash
curl -X POST \
  -H "X-Parse-Application-Id: YOUR_APP_ID" \
  -H "X-Parse-REST-API-Key: YOUR_REST_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"limit": 5}' \
  https://parseapi.back4app.com/functions/getActiveOrders
```

---

## 3. Running the Console Application

### Install Dependencies

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install mysql-connector-python requests
```

### Configure Environment Variables

Copy `.env.example` and export your credentials (or set them in your shell before running):

```env
MYSQL_HOST=localhost
MYSQL_DATABASE=logistics_system
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password

BACK4APP_APP_ID=your_back4app_app_id
BACK4APP_REST_API_KEY=your_back4app_rest_api_key
```

### Launch

```bash
python app/logistics_app.py
```

The interactive CLI supports:
1. Viewing active orders
2. Viewing courier statistics
3. Creating a new order
4. Tracking an order's event history
5. Switching live between **MySQL** and **Back4App** backends

---

## 4. Data Migration (MySQL → Back4App)

With the environment variables above configured, run:

```bash
python migrate_mysql_to_back4app.py
```

The script migrates warehouses, vehicles, couriers, products, orders, and routes while preserving relational `Pointer` mappings via `objectId` lookup tables.

---

## 5. Project Structure

```
mysql-vs-back4app-logistics/
├── app/
│   └── logistics_app.py                     # Interactive CLI supporting MySQL & Back4App
├── back4app/
│   └── cloud_functions/
│       ├── calculateDeliveryCost.js
│       ├── createOrderWithTracking.js
│       ├── getActiveOrders.js
│       └── getCourierStats.js
├── mysql/
│   ├── 01_create_database.sql               # Relational schema
│   ├── 02_insert_test_data.sql              # Sample data
│   └── 03_business_queries.sql              # Business & analytical queries
├── migrate_mysql_to_back4app.py             # MySQL → Back4App migration script
├── .env.example                             # Environment variable template
├── .gitignore
└── README.md
```

---

## 6. Troubleshooting

- **MySQL `Access denied`**: Verify `MYSQL_USER` / `MYSQL_PASSWORD` environment variables and ensure the MySQL service is running.
- **Back4App `Permission denied`**: Check Class Level Permissions (CLP) or ensure Cloud Functions use `{ useMasterKey: true }`.
- **Back4App `Invalid session token` / auth errors**: Verify `BACK4APP_APP_ID` and `BACK4APP_REST_API_KEY` (use the REST API Key, not the JavaScript Key).
