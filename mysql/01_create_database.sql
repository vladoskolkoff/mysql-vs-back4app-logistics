-- Создание базы данных для системы логистики
CREATE DATABASE IF NOT EXISTS logistics_system
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE logistics_system;

-- Таблица складов
CREATE TABLE warehouses (
                            warehouse_id INT PRIMARY KEY AUTO_INCREMENT,
                            name VARCHAR(100) NOT NULL,
                            address VARCHAR(255) NOT NULL,
                            city VARCHAR(100) NOT NULL,
                            latitude DECIMAL(10, 8),
                            longitude DECIMAL(11, 8),
                            working_hours VARCHAR(50),
                            phone VARCHAR(20),
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            INDEX idx_city (city)
) ENGINE=InnoDB;

-- Таблица транспортных средств
CREATE TABLE vehicles (
                          vehicle_id INT PRIMARY KEY AUTO_INCREMENT,
                          license_plate VARCHAR(20) UNIQUE NOT NULL,
                          vehicle_type ENUM('motorcycle', 'car', 'van', 'truck') NOT NULL,
                          capacity_kg DECIMAL(8, 2) NOT NULL,
                          capacity_m3 DECIMAL(6, 2),
                          status ENUM('active', 'maintenance', 'inactive') DEFAULT 'active',
                          year_manufactured INT,
                          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                          INDEX idx_status (status),
                          INDEX idx_type (vehicle_type)
) ENGINE=InnoDB;

-- Таблица курьеров
CREATE TABLE couriers (
                          courier_id INT PRIMARY KEY AUTO_INCREMENT,
                          first_name VARCHAR(50) NOT NULL,
                          last_name VARCHAR(50) NOT NULL,
                          phone VARCHAR(20) NOT NULL,
                          email VARCHAR(100) UNIQUE,
                          vehicle_id INT,
                          base_warehouse_id INT,
                          status ENUM('available', 'on_delivery', 'off_duty', 'on_break') DEFAULT 'available',
                          rating DECIMAL(3, 2) DEFAULT 5.00,
                          hire_date DATE,
                          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                          FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id) ON DELETE SET NULL,
                          FOREIGN KEY (base_warehouse_id) REFERENCES warehouses(warehouse_id) ON DELETE SET NULL,
                          INDEX idx_status (status),
                          INDEX idx_rating (rating)
) ENGINE=InnoDB;

-- Таблица заказов
CREATE TABLE orders (
                        order_id INT PRIMARY KEY AUTO_INCREMENT,
                        order_number VARCHAR(50) UNIQUE NOT NULL,
                        customer_name VARCHAR(100) NOT NULL,
                        customer_phone VARCHAR(20) NOT NULL,
                        customer_email VARCHAR(100),
                        pickup_address VARCHAR(255) NOT NULL,
                        pickup_latitude DECIMAL(10, 8),
                        pickup_longitude DECIMAL(11, 8),
                        delivery_address VARCHAR(255) NOT NULL,
                        delivery_latitude DECIMAL(10, 8),
                        delivery_longitude DECIMAL(11, 8),
                        distance_km DECIMAL(6, 2),
                        warehouse_id INT,
                        courier_id INT,
                        status ENUM('pending', 'assigned', 'picked_up', 'in_transit', 'delivered', 'cancelled') DEFAULT 'pending',
                        priority ENUM('standard', 'express', 'urgent') DEFAULT 'standard',
                        total_weight_kg DECIMAL(8, 2),
                        total_volume_m3 DECIMAL(6, 3),
                        delivery_cost DECIMAL(10, 2),
                        payment_status ENUM('unpaid', 'paid', 'refunded') DEFAULT 'unpaid',
                        scheduled_pickup DATETIME,
                        scheduled_delivery DATETIME,
                        actual_pickup DATETIME,
                        actual_delivery DATETIME,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id) ON DELETE SET NULL,
                        FOREIGN KEY (courier_id) REFERENCES couriers(courier_id) ON DELETE SET NULL,
                        INDEX idx_status (status),
                        INDEX idx_priority (priority),
                        INDEX idx_courier (courier_id),
                        INDEX idx_scheduled_delivery (scheduled_delivery),
                        INDEX idx_created_at (created_at)
) ENGINE=InnoDB;

-- Таблица товаров
CREATE TABLE products (
                          product_id INT PRIMARY KEY AUTO_INCREMENT,
                          sku VARCHAR(50) UNIQUE NOT NULL,
                          name VARCHAR(200) NOT NULL,
                          description TEXT,
                          category VARCHAR(50),
                          unit_weight_kg DECIMAL(8, 3),
                          unit_volume_m3 DECIMAL(6, 4),
                          fragile BOOLEAN DEFAULT FALSE,
                          requires_cooling BOOLEAN DEFAULT FALSE,
                          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                          INDEX idx_category (category),
                          INDEX idx_sku (sku)
) ENGINE=InnoDB;

-- Таблица товаров в заказе
CREATE TABLE order_items (
                             order_item_id INT PRIMARY KEY AUTO_INCREMENT,
                             order_id INT NOT NULL,
                             product_id INT NOT NULL,
                             quantity INT NOT NULL DEFAULT 1,
                             unit_price DECIMAL(10, 2),
                             total_price DECIMAL(10, 2),
                             notes TEXT,
                             FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
                             FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT,
                             INDEX idx_order (order_id),
                             INDEX idx_product (product_id)
) ENGINE=InnoDB;

-- Таблица маршрутов
CREATE TABLE routes (
                        route_id INT PRIMARY KEY AUTO_INCREMENT,
                        route_name VARCHAR(100),
                        courier_id INT NOT NULL,
                        vehicle_id INT,
                        start_warehouse_id INT,
                        route_date DATE NOT NULL,
                        planned_start_time DATETIME,
                        actual_start_time DATETIME,
                        planned_end_time DATETIME,
                        actual_end_time DATETIME,
                        total_distance_km DECIMAL(8, 2),
                        total_orders INT DEFAULT 0,
                        status ENUM('planned', 'in_progress', 'completed', 'cancelled') DEFAULT 'planned',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (courier_id) REFERENCES couriers(courier_id) ON DELETE CASCADE,
                        FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id) ON DELETE SET NULL,
                        FOREIGN KEY (start_warehouse_id) REFERENCES warehouses(warehouse_id) ON DELETE SET NULL,
                        INDEX idx_courier_date (courier_id, route_date),
                        INDEX idx_status (status)
) ENGINE=InnoDB;

-- Связь заказов с маршрутами
CREATE TABLE route_orders (
                              route_order_id INT PRIMARY KEY AUTO_INCREMENT,
                              route_id INT NOT NULL,
                              order_id INT NOT NULL,
                              sequence_number INT NOT NULL,
                              estimated_arrival DATETIME,
                              actual_arrival DATETIME,
                              FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE,
                              FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
                              UNIQUE KEY unique_route_order (route_id, order_id),
                              INDEX idx_route (route_id),
                              INDEX idx_order (order_id)
) ENGINE=InnoDB;

-- Таблица событий отслеживания
CREATE TABLE tracking_events (
                                 event_id INT PRIMARY KEY AUTO_INCREMENT,
                                 order_id INT NOT NULL,
                                 courier_id INT,
                                 event_type ENUM('created', 'assigned', 'pickup_scheduled', 'picked_up', 'in_transit',
                    'out_for_delivery', 'delivery_attempted', 'delivered', 'failed', 'cancelled') NOT NULL,
                                 status_description VARCHAR(255),
                                 latitude DECIMAL(10, 8),
                                 longitude DECIMAL(11, 8),
                                 location_description VARCHAR(255),
                                 event_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                                 notes TEXT,
                                 FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
                                 FOREIGN KEY (courier_id) REFERENCES couriers(courier_id) ON DELETE SET NULL,
                                 INDEX idx_order_timestamp (order_id, event_timestamp),
                                 INDEX idx_event_type (event_type),
                                 INDEX idx_timestamp (event_timestamp)
) ENGINE=InnoDB;

-- Таблица расчета стоимости доставки
CREATE TABLE pricing_rules (
                               rule_id INT PRIMARY KEY AUTO_INCREMENT,
                               rule_name VARCHAR(100) NOT NULL,
                               priority_type ENUM('standard', 'express', 'urgent'),
                               base_price DECIMAL(10, 2) NOT NULL,
                               price_per_km DECIMAL(10, 2) NOT NULL,
                               price_per_kg DECIMAL(10, 2) NOT NULL,
                               price_per_m3 DECIMAL(10, 2),
                               min_price DECIMAL(10, 2),
                               max_price DECIMAL(10, 2),
                               active BOOLEAN DEFAULT TRUE,
                               created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                               INDEX idx_priority (priority_type),
                               INDEX idx_active (active)
) ENGINE=InnoDB;
