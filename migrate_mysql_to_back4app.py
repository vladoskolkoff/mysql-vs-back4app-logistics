"""
Скрипт для автоматического переноса данных из MySQL в Back4App
Решает проблемы с Pointer-ами и названиями полей
"""

import os
import mysql.connector
import requests
import json
from datetime import datetime
from typing import Dict, List, Optional
import time

class MySQLToBack4AppMigrator:
    def __init__(self, mysql_config: Dict, back4app_config: Dict):
        self.mysql_config = mysql_config
        self.back4app_config = back4app_config
        
        # Маппинг objectId для связей
        self.warehouse_mapping = {}
        self.vehicle_mapping = {}
        self.courier_mapping = {}
        self.product_mapping = {}
        self.order_mapping = {}
        self.route_mapping = {}
        
        # Заголовки для Back4App API
        self.headers = {
            "X-Parse-Application-Id": back4app_config['app_id'],
            "X-Parse-REST-API-Key": back4app_config['rest_api_key'],
            "Content-Type": "application/json"
        }
        self.base_url = "https://parseapi.back4app.com"
        
    def connect_mysql(self):
        """Подключение к MySQL"""
        try:
            self.mysql_conn = mysql.connector.connect(**self.mysql_config)
            print("✅ Подключено к MySQL")
            return True
        except Exception as e:
            print(f"❌ Ошибка подключения к MySQL: {e}")
            return False
    
    def snake_to_camel(self, snake_str: str) -> str:
        """Конвертация snake_case в camelCase"""
        components = snake_str.split('_')
        return components[0] + ''.join(x.title() for x in components[1:])
    
    def create_back4app_object(self, class_name: str, data: Dict) -> Optional[str]:
        """Создать объект в Back4App и вернуть objectId"""
        url = f"{self.base_url}/classes/{class_name}"
        
        try:
            response = requests.post(url, headers=self.headers, json=data)
            if response.status_code == 201:
                object_id = response.json()['objectId']
                print(f"  ✓ Создан {class_name}: {object_id}")
                return object_id
            else:
                print(f"  ✗ Ошибка создания {class_name}: {response.text}")
                return None
        except Exception as e:
            print(f"  ✗ Исключение при создании {class_name}: {e}")
            return None
    
    def migrate_warehouses(self):
        """Миграция складов"""
        print("\n📦 Миграция Warehouses...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM warehouses")
        warehouses = cursor.fetchall()
        
        for wh in warehouses:
            data = {
                "name": wh['name'],
                "address": wh['address'],
                "city": wh['city'],
                "latitude": float(wh['latitude']) if wh['latitude'] else None,
                "longitude": float(wh['longitude']) if wh['longitude'] else None,
                "workingHours": wh['working_hours'],
                "phone": wh['phone']
            }
            
            object_id = self.create_back4app_object("Warehouse", data)
            if object_id:
                self.warehouse_mapping[wh['warehouse_id']] = object_id
            
            time.sleep(0.1)  # Задержка для избежания rate limit
        
        cursor.close()
        print(f"✅ Склады: {len(self.warehouse_mapping)}/{len(warehouses)}")
    
    def migrate_vehicles(self):
        """Миграция транспортных средств"""
        print("\n🚗 Миграция Vehicles...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM vehicles")
        vehicles = cursor.fetchall()
        
        for vh in vehicles:
            data = {
                "licensePlate": vh['license_plate'],
                "vehicleType": vh['vehicle_type'],
                "capacityKg": float(vh['capacity_kg']),
                "capacityM3": float(vh['capacity_m3']) if vh['capacity_m3'] else None,
                "status": vh['status'],
                "yearManufactured": vh['year_manufactured']
            }
            
            object_id = self.create_back4app_object("Vehicle", data)
            if object_id:
                self.vehicle_mapping[vh['vehicle_id']] = object_id
            
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ Транспорт: {len(self.vehicle_mapping)}/{len(vehicles)}")
    
    def migrate_couriers(self):
        """Миграция курьеров (с Pointer на Vehicle и Warehouse)"""
        print("\n👤 Миграция Couriers...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM couriers")
        couriers = cursor.fetchall()
        
        for cr in couriers:
            data = {
                "firstName": cr['first_name'],
                "lastName": cr['last_name'],
                "phone": cr['phone'],
                "email": cr['email'],
                "status": cr['status'],
                "rating": float(cr['rating']) if cr['rating'] else 5.0
            }
            
            # Добавить Pointer на Vehicle (если есть)
            if cr['vehicle_id'] and cr['vehicle_id'] in self.vehicle_mapping:
                data["vehicle"] = {
                    "__type": "Pointer",
                    "className": "Vehicle",
                    "objectId": self.vehicle_mapping[cr['vehicle_id']]
                }
            
            # Добавить Pointer на Warehouse (если есть)
            if cr['base_warehouse_id'] and cr['base_warehouse_id'] in self.warehouse_mapping:
                data["baseWarehouse"] = {
                    "__type": "Pointer",
                    "className": "Warehouse",
                    "objectId": self.warehouse_mapping[cr['base_warehouse_id']]
                }
            
            # Дата найма
            if cr['hire_date']:
                data["hireDate"] = {
                    "__type": "Date",
                    "iso": cr['hire_date'].strftime("%Y-%m-%dT%H:%M:%S.000Z")
                }
            
            object_id = self.create_back4app_object("Courier", data)
            if object_id:
                self.courier_mapping[cr['courier_id']] = object_id
            
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ Курьеры: {len(self.courier_mapping)}/{len(couriers)}")
    
    def migrate_products(self):
        """Миграция товаров"""
        print("\n📱 Миграция Products...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM products")
        products = cursor.fetchall()
        
        for pr in products:
            data = {
                "sku": pr['sku'],
                "name": pr['name'],
                "description": pr['description'],
                "category": pr['category'],
                "unitWeightKg": float(pr['unit_weight_kg']) if pr['unit_weight_kg'] else None,
                "unitVolumeM3": float(pr['unit_volume_m3']) if pr['unit_volume_m3'] else None,
                "fragile": bool(pr['fragile']),
                "requiresCooling": bool(pr['requires_cooling'])
            }
            
            object_id = self.create_back4app_object("product", data)
            if object_id:
                self.product_mapping[pr['product_id']] = object_id
            
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ Товары: {len(self.product_mapping)}/{len(products)}")
    
    def migrate_orders(self):
        """Миграция заказов (с Pointer на Warehouse и Courier)"""
        print("\n📦 Миграция Orders...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM orders")
        orders = cursor.fetchall()
        
        for order in orders:
            data = {
                "orderNumber": order['order_number'],
                "customerName": order['customer_name'],
                "customerPhone": order['customer_phone'],
                "customerEmail": order['customer_email'],
                "pickupAddress": order['pickup_address'],
                "pickupLatitude": float(order['pickup_latitude']) if order['pickup_latitude'] else None,
                "pickupLongitude": float(order['pickup_longitude']) if order['pickup_longitude'] else None,
                "deliveryAddress": order['delivery_address'],
                "deliveryLatitude": float(order['delivery_latitude']) if order['delivery_latitude'] else None,
                "deliveryLongitude": float(order['delivery_longitude']) if order['delivery_longitude'] else None,
                "distanceKm": float(order['distance_km']) if order['distance_km'] else None,
                "status": order['status'],
                "priority": order['priority'],
                "totalWeightKg": float(order['total_weight_kg']) if order['total_weight_kg'] else None,
                "totalVolumeM3": float(order['total_volume_m3']) if order['total_volume_m3'] else None,
                "deliveryCost": float(order['delivery_cost']) if order['delivery_cost'] else None,
                "paymentStatus": order['payment_status']
            }
            
            # Pointer на Warehouse
            if order['warehouse_id'] and order['warehouse_id'] in self.warehouse_mapping:
                data["warehouse"] = {
                    "__type": "Pointer",
                    "className": "Warehouse",
                    "objectId": self.warehouse_mapping[order['warehouse_id']]
                }
            
            # Pointer на Courier
            if order['courier_id'] and order['courier_id'] in self.courier_mapping:
                data["courier"] = {
                    "__type": "Pointer",
                    "className": "Courier",
                    "objectId": self.courier_mapping[order['courier_id']]
                }
            
            # Даты
            for date_field in ['scheduled_pickup', 'scheduled_delivery', 'actual_pickup', 'actual_delivery']:
                camel_field = self.snake_to_camel(date_field)
                if order[date_field]:
                    data[camel_field] = {
                        "__type": "Date",
                        "iso": order[date_field].strftime("%Y-%m-%dT%H:%M:%S.000Z")
                    }
            
            object_id = self.create_back4app_object("Order", data)
            if object_id:
                self.order_mapping[order['order_id']] = object_id
            
            time.sleep(0.15)  
        
        cursor.close()
        print(f"✅ Заказы: {len(self.order_mapping)}/{len(orders)}")
    
    def migrate_order_items(self):
        """Миграция товаров в заказах"""
        print("\n📋 Миграция OrderItems...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM order_items")
        items = cursor.fetchall()
        
        success_count = 0
        for item in items:
            # Пропустить если нет маппинга
            if item['order_id'] not in self.order_mapping:
                print(f"  ⚠️ Пропущен OrderItem: order_id {item['order_id']} не найден")
                continue
            if item['product_id'] not in self.product_mapping:
                print(f"  ⚠️ Пропущен OrderItem: product_id {item['product_id']} не найден")
                continue
            
            data = {
                "order": {
                    "__type": "Pointer",
                    "className": "Order",
                    "objectId": self.order_mapping[item['order_id']]
                },
                "product": {
                    "__type": "Pointer",
                    "className": "product",
                    "objectId": self.product_mapping[item['product_id']]
                },
                "quantity": item['quantity'],
                "unitPrice": float(item['unit_price']) if item['unit_price'] else None,
                "totalPrice": float(item['total_price']) if item['total_price'] else None,
                "notes": item['notes']
            }
            
            if self.create_back4app_object("OrderItem", data):
                success_count += 1
            
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ Товары в заказах: {success_count}/{len(items)}")
    
    def migrate_routes(self):
        """Миграция маршрутов"""
        print("\n🗺️ Миграция Routes...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM routes")
        routes = cursor.fetchall()
        
        for route in routes:
            data = {
                "routeName": route['route_name'],
                "routeDate": {
                    "__type": "Date",
                    "iso": route['route_date'].strftime("%Y-%m-%dT%H:%M:%S.000Z")
                } if route['route_date'] else None,
                "totalDistanceKm": float(route['total_distance_km']) if route['total_distance_km'] else None,
                "totalOrders": route['total_orders'],
                "status": route['status']
            }
            
            # Pointers
            if route['courier_id'] and route['courier_id'] in self.courier_mapping:
                data["courier"] = {
                    "__type": "Pointer",
                    "className": "Courier",
                    "objectId": self.courier_mapping[route['courier_id']]
                }
            
            if route['vehicle_id'] and route['vehicle_id'] in self.vehicle_mapping:
                data["vehicle"] = {
                    "__type": "Pointer",
                    "className": "Vehicle",
                    "objectId": self.vehicle_mapping[route['vehicle_id']]
                }
            
            if route['start_warehouse_id'] and route['start_warehouse_id'] in self.warehouse_mapping:
                data["startWarehouse"] = {
                    "__type": "Pointer",
                    "className": "Warehouse",
                    "objectId": self.warehouse_mapping[route['start_warehouse_id']]
                }
            
            # Даты
            for field in ['planned_start_time', 'actual_start_time', 'planned_end_time', 'actual_end_time']:
                if route[field]:
                    data[self.snake_to_camel(field)] = {
                        "__type": "Date",
                        "iso": route[field].strftime("%Y-%m-%dT%H:%M:%S.000Z")
                    }
            
            object_id = self.create_back4app_object("Route", data)
            if object_id:
                self.route_mapping[route['route_id']] = object_id
            
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ Маршруты: {len(self.route_mapping)}/{len(routes)}")
    
    def migrate_route_orders(self):
        """Миграция связей маршрутов и заказов"""
        print("\n🔗 Миграция RouteOrders...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM route_orders")
        route_orders = cursor.fetchall()
        
        success_count = 0
        for ro in route_orders:
            if ro['route_id'] not in self.route_mapping or ro['order_id'] not in self.order_mapping:
                continue
            
            data = {
                "route": {
                    "__type": "Pointer",
                    "className": "Route",
                    "objectId": self.route_mapping[ro['route_id']]
                },
                "order": {
                    "__type": "Pointer",
                    "className": "Order",
                    "objectId": self.order_mapping[ro['order_id']]
                },
                "sequenceNumber": ro['sequence_number']
            }
            
            # Даты
            if ro['estimated_arrival']:
                data["estimatedArrival"] = {
                    "__type": "Date",
                    "iso": ro['estimated_arrival'].strftime("%Y-%m-%dT%H:%M:%S.000Z")
                }
            if ro['actual_arrival']:
                data["actualArrival"] = {
                    "__type": "Date",
                    "iso": ro['actual_arrival'].strftime("%Y-%m-%dT%H:%M:%S.000Z")
                }
            
            if self.create_back4app_object("RouteOrder", data):
                success_count += 1
            
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ Связи маршрутов: {success_count}/{len(route_orders)}")
    
    def migrate_tracking_events(self):
        """Миграция событий трекинга"""
        print("\n📍 Миграция TrackingEvents...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM tracking_events")
        events = cursor.fetchall()
        
        success_count = 0
        for event in events:
            if event['order_id'] not in self.order_mapping:
                continue
            
            data = {
                "order": {
                    "__type": "Pointer",
                    "className": "Order",
                    "objectId": self.order_mapping[event['order_id']]
                },
                "eventType": event['event_type'],
                "statusDescription": event['status_description'],
                "latitude": float(event['latitude']) if event['latitude'] else None,
                "longitude": float(event['longitude']) if event['longitude'] else None,
                "locationDescription": event['location_description'],
                "notes": event['notes']
            }
            
            # Courier pointer (если есть)
            if event['courier_id'] and event['courier_id'] in self.courier_mapping:
                data["courier"] = {
                    "__type": "Pointer",
                    "className": "Courier",
                    "objectId": self.courier_mapping[event['courier_id']]
                }
            
            if self.create_back4app_object("TrackingEvent", data):
                success_count += 1
            
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ События трекинга: {success_count}/{len(events)}")
    
    def migrate_pricing_rules(self):
        """Миграция правил ценообразования"""
        print("\n💰 Миграция PricingRules...")
        cursor = self.mysql_conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM pricing_rules")
        rules = cursor.fetchall()
        
        for rule in rules:
            data = {
                "ruleName": rule['rule_name'],
                "priorityType": rule['priority_type'],
                "basePrice": float(rule['base_price']),
                "pricePerKm": float(rule['price_per_km']),
                "pricePerKg": float(rule['price_per_kg']),
                "pricePerM3": float(rule['price_per_m3']) if rule['price_per_m3'] else None,
                "minPrice": float(rule['min_price']) if rule['min_price'] else None,
                "maxPrice": float(rule['max_price']) if rule['max_price'] else None,
                "active": bool(rule['active'])
            }
            
            self.create_back4app_object("PricingRule", data)
            time.sleep(0.1)
        
        cursor.close()
        print(f"✅ Правила ценообразования: {len(rules)}")
    
    def run_migration(self):
        """Запуск полной миграции"""
        print("="*60)
        print("🚀 МИГРАЦИЯ ДАННЫХ: MySQL → Back4App")
        print("="*60)
        
        if not self.connect_mysql():
            return False
        
        try:
            self.migrate_warehouses()
            self.migrate_vehicles()
            self.migrate_couriers()
            self.migrate_products()
            self.migrate_orders()
            self.migrate_order_items()
            self.migrate_routes()
            self.migrate_route_orders()
            self.migrate_tracking_events()
            self.migrate_pricing_rules()
            
            print("\n" + "="*60)
            print("✅ МИГРАЦИЯ ЗАВЕРШЕНА УСПЕШНО!")
            print("="*60)
            print("\n📊 Статистика:")
            print(f"  Склады: {len(self.warehouse_mapping)}")
            print(f"  Транспорт: {len(self.vehicle_mapping)}")
            print(f"  Курьеры: {len(self.courier_mapping)}")
            print(f"  Товары: {len(self.product_mapping)}")
            print(f"  Заказы: {len(self.order_mapping)}")
            print(f"  Маршруты: {len(self.route_mapping)}")
            
            return True
            
        except Exception as e:
            print(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            if hasattr(self, 'mysql_conn'):
                self.mysql_conn.close()
                print("\n✅ Отключено от MySQL")


if __name__ == "__main__":
    mysql_config = {
        'host': os.getenv('MYSQL_HOST', 'localhost'),
        'database': os.getenv('MYSQL_DATABASE', 'logistics_system'),
        'user': os.getenv('MYSQL_USER', 'root'),
        'password': os.getenv('MYSQL_PASSWORD', 'your_mysql_password')
    }
    
    back4app_config = {
        'app_id': os.getenv('BACK4APP_APP_ID', 'your_back4app_app_id'),
        'rest_api_key': os.getenv('BACK4APP_REST_API_KEY', 'your_back4app_rest_api_key')
    }
    
    # Запуск миграции
    migrator = MySQLToBack4AppMigrator(mysql_config, back4app_config)
    migrator.run_migration()
