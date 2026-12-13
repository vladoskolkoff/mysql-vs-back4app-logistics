"""
Консольное приложение для системы логистики
Поддерживает работу с MySQL и Back4App
"""

import mysql.connector
from mysql.connector import Error
import requests
import json
from datetime import datetime
from typing import List, Dict, Optional
import os


class MySQLLogistics:
    """Класс для работы с MySQL базой данных"""
    
    def __init__(self, host: str, database: str, user: str, password: str):
        self.host = host
        self.database = database
        self.user = user
        self.password = password
        self.connection = None
    
    def connect(self):
        """Подключение к базе данных"""
        try:
            self.connection = mysql.connector.connect(
                host=self.host,
                database=self.database,
                user=self.user,
                password=self.password
            )
            if self.connection.is_connected():
                print(f"✓ Подключено к MySQL: {self.database}")
                return True
        except Error as e:
            print(f"✗ Ошибка подключения к MySQL: {e}")
            return False
    
    def disconnect(self):
        """Отключение от базы данных"""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            print("✓ Отключено от MySQL")
    
    def get_active_orders(self) -> List[Dict]:
        """Получить список активных заказов"""
        query = """
        SELECT 
            o.order_id,
            o.order_number,
            o.customer_name,
            o.status,
            o.priority,
            o.delivery_address,
            o.delivery_cost,
            CONCAT(c.first_name, ' ', c.last_name) AS courier_name
        FROM orders o
        LEFT JOIN couriers c ON o.courier_id = c.courier_id
        WHERE o.status IN ('pending', 'assigned', 'picked_up', 'in_transit')
        ORDER BY o.priority DESC, o.scheduled_delivery ASC
        LIMIT 10
        """
        
        cursor = self.connection.cursor(dictionary=True)
        cursor.execute(query)
        results = cursor.fetchall()
        cursor.close()
        return results
    
    def get_courier_stats(self, courier_id: int) -> Optional[Dict]:
        """Получить статистику по курьеру"""
        query = """
        SELECT 
            c.courier_id,
            CONCAT(c.first_name, ' ', c.last_name) AS courier_name,
            c.rating,
            c.status,
            COUNT(DISTINCT o.order_id) AS total_orders,
            COUNT(DISTINCT CASE WHEN o.status = 'delivered' THEN o.order_id END) AS delivered_orders,
            ROUND(AVG(o.delivery_cost), 2) AS avg_cost
        FROM couriers c
        LEFT JOIN orders o ON c.courier_id = o.courier_id
        WHERE c.courier_id = %s
        GROUP BY c.courier_id, c.first_name, c.last_name, c.rating, c.status
        """
        
        cursor = self.connection.cursor(dictionary=True)
        cursor.execute(query, (courier_id,))
        result = cursor.fetchone()
        cursor.close()
        return result
    
    def create_order(self, order_data: Dict) -> int:
        """Создать новый заказ"""
        query = """
        INSERT INTO orders (
            order_number, customer_name, customer_phone,
            pickup_address, delivery_address,
            distance_km, warehouse_id, status, priority,
            total_weight_kg, delivery_cost, payment_status,
            scheduled_delivery
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        """
        
        cursor = self.connection.cursor()
        cursor.execute(query, (
            order_data['order_number'],
            order_data['customer_name'],
            order_data['customer_phone'],
            order_data['pickup_address'],
            order_data['delivery_address'],
            order_data['distance_km'],
            order_data['warehouse_id'],
            'pending',
            order_data['priority'],
            order_data['total_weight_kg'],
            order_data['delivery_cost'],
            'unpaid',
            order_data['scheduled_delivery']
        ))
        self.connection.commit()
        order_id = cursor.lastrowid
        cursor.close()
        
        # Создать событие трекинга
        self._create_tracking_event(order_id, 'created', 'Заказ создан')
        
        return order_id
    
    def _create_tracking_event(self, order_id: int, event_type: str, description: str):
        """Создать событие трекинга"""
        query = """
        INSERT INTO tracking_events (order_id, event_type, status_description)
        VALUES (%s, %s, %s)
        """
        cursor = self.connection.cursor()
        cursor.execute(query, (order_id, event_type, description))
        self.connection.commit()
        cursor.close()
    
    def get_order_tracking(self, order_number: str) -> List[Dict]:
        """Получить историю трекинга заказа"""
        query = """
        SELECT 
            te.event_type,
            te.status_description,
            te.event_timestamp,
            te.location_description,
            CONCAT(c.first_name, ' ', c.last_name) AS courier_name
        FROM orders o
        JOIN tracking_events te ON o.order_id = te.order_id
        LEFT JOIN couriers c ON te.courier_id = c.courier_id
        WHERE o.order_number = %s
        ORDER BY te.event_timestamp ASC
        """
        
        cursor = self.connection.cursor(dictionary=True)
        cursor.execute(query, (order_number,))
        results = cursor.fetchall()
        cursor.close()
        return results


class Back4AppLogistics:
    """Класс для работы с Back4App"""
    
    def __init__(self, app_id: str, rest_api_key: str):
        self.app_id = app_id
        self.rest_api_key = rest_api_key
        self.base_url = "https://parseapi.back4app.com"
        self.headers = {
            "X-Parse-Application-Id": app_id,
            "X-Parse-REST-API-Key": rest_api_key,
            "Content-Type": "application/json"
        }
        print(f"✓ Инициализирован Back4App клиент")
    
    def get_active_orders(self) -> List[Dict]:
        """Получить список активных заказов"""
        url = f"{self.base_url}/classes/Order"
        params = {
            "where": json.dumps({
                "status": {"$in": ["pending", "assigned", "picked_up", "in_transit"]}
            }),
            "include": "courier",
            "order": "-priority,scheduledDelivery",
            "limit": 10
        }
        
        response = requests.get(url, headers=self.headers, params=params)
        if response.status_code == 200:
            results = response.json().get('results', [])
            return self._format_orders(results)
        else:
            print(f"✗ Ошибка получения заказов: {response.text}")
            return []
    
    def _format_orders(self, orders: List[Dict]) -> List[Dict]:
        """Форматировать заказы для единообразного вывода"""
        formatted = []
        for order in orders:
            courier_name = None
            if 'courier' in order and order['courier']:
                courier = order['courier']
                courier_name = f"{courier.get('firstName', '')} {courier.get('lastName', '')}"
            
            formatted.append({
                'order_id': order.get('objectId'),
                'order_number': order.get('orderNumber'),
                'customer_name': order.get('customerName'),
                'status': order.get('status'),
                'priority': order.get('priority'),
                'delivery_address': order.get('deliveryAddress'),
                'delivery_cost': order.get('deliveryCost'),
                'courier_name': courier_name
            })
        return formatted
    
    def get_courier_stats(self, courier_id: str) -> Optional[Dict]:
        """Получить статистику по курьеру"""
        # Получить данные курьера
        url = f"{self.base_url}/classes/Courier/{courier_id}"
        response = requests.get(url, headers=self.headers)
        
        if response.status_code != 200:
            print(f"✗ Ошибка получения курьера: {response.text}")
            return None
        
        courier = response.json()
        
        # Получить заказы курьера
        orders_url = f"{self.base_url}/classes/Order"
        orders_params = {
            "where": json.dumps({
                "courier": {
                    "__type": "Pointer",
                    "className": "Courier",
                    "objectId": courier_id
                }
            })
        }
        
        orders_response = requests.get(orders_url, headers=self.headers, params=orders_params)
        orders = orders_response.json().get('results', []) if orders_response.status_code == 200 else []
        
        # Подсчет статистики
        total_orders = len(orders)
        delivered_orders = sum(1 for o in orders if o.get('status') == 'delivered')
        avg_cost = sum(o.get('deliveryCost', 0) for o in orders) / total_orders if total_orders > 0 else 0
        
        return {
            'courier_id': courier_id,
            'courier_name': f"{courier.get('firstName', '')} {courier.get('lastName', '')}",
            'rating': courier.get('rating'),
            'status': courier.get('status'),
            'total_orders': total_orders,
            'delivered_orders': delivered_orders,
            'avg_cost': round(avg_cost, 2)
        }
    
    def create_order(self, order_data: Dict) -> str:
        """Создать новый заказ"""
        url = f"{self.base_url}/classes/Order"
        
        # Получить ссылку на склад
        warehouse_pointer = {
            "__type": "Pointer",
            "className": "Warehouse",
            "objectId": order_data['warehouse_id']
        }
        
        data = {
            "orderNumber": order_data['order_number'],
            "customerName": order_data['customer_name'],
            "customerPhone": order_data['customer_phone'],
            "pickupAddress": order_data['pickup_address'],
            "deliveryAddress": order_data['delivery_address'],
            "distanceKm": order_data['distance_km'],
            "warehouse": warehouse_pointer,
            "status": "pending",
            "priority": order_data['priority'],
            "totalWeightKg": order_data['total_weight_kg'],
            "deliveryCost": order_data['delivery_cost'],
            "paymentStatus": "unpaid",
            "scheduledDelivery": {
                "__type": "Date",
                "iso": order_data['scheduled_delivery']
            }
        }
        
        response = requests.post(url, headers=self.headers, json=data)
        
        if response.status_code == 201:
            order_id = response.json().get('objectId')
            # Создать событие трекинга
            self._create_tracking_event(order_id, 'created', 'Заказ создан')
            return order_id
        else:
            print(f"✗ Ошибка создания заказа: {response.text}")
            return None
    
    def _create_tracking_event(self, order_id: str, event_type: str, description: str):
        """Создать событие трекинга"""
        url = f"{self.base_url}/classes/TrackingEvent"
        
        order_pointer = {
            "__type": "Pointer",
            "className": "Order",
            "objectId": order_id
        }
        
        data = {
            "order": order_pointer,
            "eventType": event_type,
            "statusDescription": description
        }
        
        requests.post(url, headers=self.headers, json=data)
    
    def get_order_tracking(self, order_number: str) -> List[Dict]:
        """Получить историю трекинга заказа"""
        # Сначала найти заказ по номеру
        orders_url = f"{self.base_url}/classes/Order"
        orders_params = {
            "where": json.dumps({"orderNumber": order_number}),
            "limit": 1
        }
        
        orders_response = requests.get(orders_url, headers=self.headers, params=orders_params)
        if orders_response.status_code != 200:
            return []
        
        orders = orders_response.json().get('results', [])
        if not orders:
            return []
        
        order_id = orders[0]['objectId']
        
        # Получить события трекинга
        events_url = f"{self.base_url}/classes/TrackingEvent"
        events_params = {
            "where": json.dumps({
                "order": {
                    "__type": "Pointer",
                    "className": "Order",
                    "objectId": order_id
                }
            }),
            "include": "courier",
            "order": "createdAt"
        }
        
        events_response = requests.get(events_url, headers=self.headers, params=events_params)
        if events_response.status_code != 200:
            return []
        
        events = events_response.json().get('results', [])
        
        # Форматировать события
        formatted = []
        for event in events:
            courier_name = None
            if 'courier' in event and event['courier']:
                courier = event['courier']
                courier_name = f"{courier.get('firstName', '')} {courier.get('lastName', '')}"
            
            formatted.append({
                'event_type': event.get('eventType'),
                'status_description': event.get('statusDescription'),
                'event_timestamp': event.get('createdAt'),
                'location_description': event.get('locationDescription'),
                'courier_name': courier_name
            })
        
        return formatted


def print_menu():
    """Вывести главное меню"""
    print("\n" + "="*60)
    print("СИСТЕМА УПРАВЛЕНИЯ ЛОГИСТИКОЙ")
    print("="*60)
    print("1. Показать активные заказы")
    print("2. Статистика по курьеру")
    print("3. Создать новый заказ")
    print("4. Отследить заказ")
    print("5. Переключить базу данных")
    print("0. Выход")
    print("="*60)


def print_orders(orders: List[Dict]):
    """Вывести список заказов"""
    if not orders:
        print("\n✗ Заказы не найдены")
        return
    
    print(f"\n{'№':<5} {'Номер заказа':<18} {'Клиент':<20} {'Статус':<12} {'Приоритет':<10} {'Курьер':<20} {'Стоимость':<10}")
    print("-" * 120)
    
    for i, order in enumerate(orders, 1):
        print(f"{i:<5} {order['order_number']:<18} {order['customer_name']:<20} "
              f"{order['status']:<12} {order['priority']:<10} "
              f"{order.get('courier_name', 'Не назначен') or 'Не назначен':<20} "
              f"{order.get('delivery_cost', 0):<10.2f}")


def print_courier_stats(stats: Dict):
    """Вывести статистику курьера"""
    if not stats:
        print("\n✗ Курьер не найден")
        return
    
    print("\n" + "="*60)
    print(f"Курьер: {stats['courier_name']}")
    print(f"Рейтинг: {stats['rating']}")
    print(f"Статус: {stats['status']}")
    print(f"Всего заказов: {stats['total_orders']}")
    print(f"Доставлено: {stats['delivered_orders']}")
    print(f"Средняя стоимость: {stats['avg_cost']:.2f} руб.")
    print("="*60)


def print_tracking(events: List[Dict]):
    """Вывести историю трекинга"""
    if not events:
        print("\n✗ События не найдены")
        return
    
    print("\n" + "="*80)
    print("ИСТОРИЯ ОТСЛЕЖИВАНИЯ ЗАКАЗА")
    print("="*80)
    
    for event in events:
        timestamp = event['event_timestamp']
        if isinstance(timestamp, dict):
            timestamp = timestamp.get('iso', '')
        
        print(f"\n[{timestamp}]")
        print(f"  Событие: {event['event_type']}")
        print(f"  Описание: {event['status_description']}")
        if event.get('courier_name'):
            print(f"  Курьер: {event['courier_name']}")
        if event.get('location_description'):
            print(f"  Локация: {event['location_description']}")


def main():
    """Главная функция"""
    # Конфигурация MySQL
    mysql_config = {
        'host': os.getenv('MYSQL_HOST', 'localhost'),
        'database': os.getenv('MYSQL_DATABASE', 'logistics_system'),
        'user': os.getenv('MYSQL_USER', 'root'),
        'password': os.getenv('MYSQL_PASSWORD', 'your_mysql_password')
    }
    
    # Конфигурация Back4App
    back4app_config = {
        'app_id': os.getenv('BACK4APP_APP_ID', 'your_back4app_app_id'),
        'rest_api_key': os.getenv('BACK4APP_REST_API_KEY', 'your_back4app_rest_api_key')
    }
    
    # Инициализация
    mysql_db = MySQLLogistics(**mysql_config)
    back4app_db = Back4AppLogistics(**back4app_config)
    
    # Подключение к MySQL
    if not mysql_db.connect():
        print("⚠ Работа будет продолжена только с Back4App")
        current_db = back4app_db
        db_name = "Back4App"
    else:
        current_db = mysql_db
        db_name = "MySQL"
    
    try:
        while True:
            print(f"\nТекущая база данных: {db_name}")
            print_menu()
            choice = input("\nВыберите действие: ").strip()
            
            if choice == '1':
                print("\n⏳ Загрузка активных заказов...")
                orders = current_db.get_active_orders()
                print_orders(orders)
            
            elif choice == '2':
                courier_id = input("\nВведите ID курьера: ").strip()
                print("\n⏳ Загрузка статистики...")
                stats = current_db.get_courier_stats(courier_id)
                print_courier_stats(stats)
            
            elif choice == '3':
                print("\n=== СОЗДАНИЕ НОВОГО ЗАКАЗА ===")
                order_data = {
                    'order_number': input("Номер заказа: ").strip(),
                    'customer_name': input("Имя клиента: ").strip(),
                    'customer_phone': input("Телефон клиента: ").strip(),
                    'pickup_address': input("Адрес забора: ").strip(),
                    'delivery_address': input("Адрес доставки: ").strip(),
                    'distance_km': float(input("Расстояние (км): ").strip()),
                    'warehouse_id': input("ID склада: ").strip(),
                    'priority': input("Приоритет (standard/express/urgent): ").strip(),
                    'total_weight_kg': float(input("Вес (кг): ").strip()),
                    'delivery_cost': float(input("Стоимость доставки: ").strip()),
                    'scheduled_delivery': input("Планируемая доставка (YYYY-MM-DD HH:MM:SS): ").strip()
                }
                
                print("\n⏳ Создание заказа...")
                order_id = current_db.create_order(order_data)
                if order_id:
                    print(f"✓ Заказ создан успешно! ID: {order_id}")
            
            elif choice == '4':
                order_number = input("\nВведите номер заказа: ").strip()
                print("\n⏳ Загрузка истории...")
                events = current_db.get_order_tracking(order_number)
                print_tracking(events)
            
            elif choice == '5':
                if db_name == "MySQL":
                    current_db = back4app_db
                    db_name = "Back4App"
                else:
                    current_db = mysql_db
                    db_name = "MySQL"
                print(f"\n✓ Переключено на {db_name}")
            
            elif choice == '0':
                print("\n👋 До свидания!")
                break
            
            else:
                print("\n✗ Неверный выбор, попробуйте снова")
    
    finally:
        mysql_db.disconnect()


if __name__ == "__main__":
    main()
