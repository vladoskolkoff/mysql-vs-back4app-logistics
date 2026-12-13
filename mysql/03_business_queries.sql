USE logistics_system;

-- ============================================================================
-- Запрос 1: Оптимизация маршрутов
-- Найти все заказы в определенном районе, которые могут быть объединены
-- в один маршрут (на основе близости адресов доставки и доступности курьеров)
-- ============================================================================

SELECT
    o.order_id,
    o.order_number,
    o.customer_name,
    o.delivery_address,
    o.distance_km,
    o.total_weight_kg,
    o.priority,
    o.scheduled_delivery,
    c.first_name AS courier_first_name,
    c.last_name AS courier_last_name,
    c.status AS courier_status,
    v.vehicle_type,
    v.capacity_kg,
    w.name AS warehouse_name,
    -- Вычисление "близости" заказов (упрощенная формула на основе координат)
    SQRT(
            POW(o.delivery_latitude - 55.751244, 2) +
            POW(o.delivery_longitude - 37.618423, 2)
    ) AS distance_from_center
FROM orders o
         LEFT JOIN couriers c ON o.courier_id = c.courier_id
         LEFT JOIN vehicles v ON c.vehicle_id = v.vehicle_id
         LEFT JOIN warehouses w ON o.warehouse_id = w.warehouse_id
WHERE
    o.status IN ('pending', 'assigned')
  AND o.scheduled_delivery >= NOW()
  AND o.scheduled_delivery <= DATE_ADD(NOW(), INTERVAL 4 HOUR)
  -- Фильтр по району (заказы в радиусе ~10км от центра)
  AND SQRT(
              POW(o.delivery_latitude - 55.751244, 2) +
              POW(o.delivery_longitude - 37.618423, 2)
      ) <= 0.1
ORDER BY
    distance_from_center ASC,
    o.priority DESC,
    o.scheduled_delivery ASC;

-- ============================================================================
-- Запрос 2: Расчет стоимости доставки
-- Рассчитать итоговую стоимость доставки для заказа на основе правил
-- ценообразования (вес, объем, расстояние, приоритет)
-- ============================================================================

SELECT
    o.order_id,
    o.order_number,
    o.customer_name,
    o.distance_km,
    o.total_weight_kg,
    o.total_volume_m3,
    o.priority,
    pr.rule_name,
    pr.base_price,
    pr.price_per_km,
    pr.price_per_kg,
    pr.price_per_m3,
    -- Расчет стоимости по формуле
    GREATEST(
            pr.min_price,
            LEAST(
                    pr.max_price,
                    pr.base_price +
                    (o.distance_km * pr.price_per_km) +
                    (o.total_weight_kg * pr.price_per_kg) +
                    (IFNULL(o.total_volume_m3, 0) * IFNULL(pr.price_per_m3, 0))
            )
    ) AS calculated_delivery_cost,
    o.delivery_cost AS actual_delivery_cost,
    -- Разница между расчетной и фактической стоимостью
    o.delivery_cost - GREATEST(
            pr.min_price,
            LEAST(
                    pr.max_price,
                    pr.base_price +
                    (o.distance_km * pr.price_per_km) +
                    (o.total_weight_kg * pr.price_per_kg) +
                    (IFNULL(o.total_volume_m3, 0) * IFNULL(pr.price_per_m3, 0))
            )
                      ) AS price_difference
FROM orders o
         JOIN pricing_rules pr ON o.priority = pr.priority_type AND pr.active = TRUE
WHERE o.order_id IN (1, 2, 3, 6, 8)
ORDER BY o.order_id;

-- ============================================================================
-- Запрос 3: Эффективность курьеров
-- Найти статистику по каждому курьеру: количество доставок, средний рейтинг,
-- среднее время доставки, процент успешных доставок
-- ============================================================================

SELECT
    c.courier_id,
    CONCAT(c.first_name, ' ', c.last_name) AS courier_name,
    c.rating AS current_rating,
    c.status AS current_status,
    v.vehicle_type,
    v.license_plate,
    -- Статистика по заказам
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'delivered' THEN o.order_id END) AS delivered_orders,
    COUNT(DISTINCT CASE WHEN o.status IN ('pending', 'assigned', 'picked_up', 'in_transit') THEN o.order_id END) AS active_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'cancelled' THEN o.order_id END) AS cancelled_orders,
    -- Процент успешных доставок
    ROUND(
            COUNT(DISTINCT CASE WHEN o.status = 'delivered' THEN o.order_id END) * 100.0 /
            NULLIF(COUNT(DISTINCT o.order_id), 0),
            2
    ) AS success_rate_percent,
    -- Средняя стоимость доставки
    ROUND(AVG(o.delivery_cost), 2) AS avg_delivery_cost,
    -- Общая дистанция
    ROUND(SUM(o.distance_km), 2) AS total_distance_km,
    -- Среднее время доставки (в минутах)
    ROUND(
            AVG(
                    CASE
                        WHEN o.actual_delivery IS NOT NULL AND o.actual_pickup IS NOT NULL
                            THEN TIMESTAMPDIFF(MINUTE, o.actual_pickup, o.actual_delivery)
                        END
            ),
            2
    ) AS avg_delivery_time_minutes
FROM couriers c
         LEFT JOIN vehicles v ON c.vehicle_id = v.vehicle_id
         LEFT JOIN orders o ON c.courier_id = o.courier_id
GROUP BY
    c.courier_id,
    c.first_name,
    c.last_name,
    c.rating,
    c.status,
    v.vehicle_type,
    v.license_plate
ORDER BY total_orders DESC, success_rate_percent DESC;

-- ============================================================================
-- Запрос 4: История трекинга заказа с деталями
-- Получить полную историю перемещения заказа с информацией о курьере
-- ============================================================================

SELECT
    o.order_number,
    o.customer_name,
    o.status AS current_status,
    te.event_type,
    te.status_description,
    te.event_timestamp,
    CONCAT(c.first_name, ' ', c.last_name) AS courier_name,
    c.phone AS courier_phone,
    te.latitude,
    te.longitude,
    te.location_description,
    te.notes,
    -- Время между событиями
    TIMESTAMPDIFF(
        MINUTE,
            LAG(te.event_timestamp) OVER (PARTITION BY o.order_id ORDER BY te.event_timestamp),
            te.event_timestamp
    ) AS minutes_since_last_event
FROM orders o
         JOIN tracking_events te ON o.order_id = te.order_id
         LEFT JOIN couriers c ON te.courier_id = c.courier_id
WHERE o.order_number = 'ORD-2026-00001'
ORDER BY te.event_timestamp ASC;

-- ============================================================================
-- Запрос 5: Анализ проблемных заказов
-- Найти заказы, которые находятся в статусе доставки дольше ожидаемого времени
-- или имеют другие проблемы
-- ============================================================================

SELECT
    o.order_id,
    o.order_number,
    o.customer_name,
    o.customer_phone,
    o.status,
    o.priority,
    o.scheduled_delivery,
    o.delivery_address,
    CONCAT(c.first_name, ' ', c.last_name) AS courier_name,
    c.phone AS courier_phone,
    c.status AS courier_status,
    -- Время опоздания (если заказ не доставлен к запланированному времени)
    CASE
        WHEN o.status NOT IN ('delivered', 'cancelled')
            AND o.scheduled_delivery < NOW()
            THEN TIMESTAMPDIFF(MINUTE, o.scheduled_delivery, NOW())
        ELSE 0
        END AS delay_minutes,
    -- Количество событий по заказу
    (SELECT COUNT(*) FROM tracking_events te WHERE te.order_id = o.order_id) AS total_events,
    -- Последнее событие
    (SELECT te2.event_type
     FROM tracking_events te2
     WHERE te2.order_id = o.order_id
     ORDER BY te2.event_timestamp DESC
        LIMIT 1) AS last_event,
    -- Время последнего обновления
    (SELECT te3.event_timestamp
     FROM tracking_events te3
     WHERE te3.order_id = o.order_id
     ORDER BY te3.event_timestamp DESC
     LIMIT 1) AS last_update,
    -- Минут с последнего обновления
    TIMESTAMPDIFF(
        MINUTE,
        (SELECT te4.event_timestamp
         FROM tracking_events te4
         WHERE te4.order_id = o.order_id
         ORDER BY te4.event_timestamp DESC
         LIMIT 1),
        NOW()
    ) AS minutes_since_last_update
FROM orders o
    LEFT JOIN couriers c ON o.courier_id = c.courier_id
WHERE
    o.status NOT IN ('delivered', 'cancelled')
  AND (
-- Опоздание по графику
    o.scheduled_delivery < NOW()
   OR
-- Долгое время без обновлений (>60 минут)
    TIMESTAMPDIFF(
    MINUTE,
    (SELECT te5.event_timestamp
    FROM tracking_events te5
    WHERE te5.order_id = o.order_id
    ORDER BY te5.event_timestamp DESC
    LIMIT 1),
    NOW()
    ) > 60
    )
ORDER BY delay_minutes DESC, minutes_since_last_update DESC;

-- ============================================================================
-- Запрос 6: Аналитика по складам
-- Получить статистику по каждому складу: загруженность, количество заказов
-- ============================================================================

SELECT
    w.warehouse_id,
    w.name AS warehouse_name,
    w.city,
    w.address,
    -- Количество закрепленных курьеров
    COUNT(DISTINCT c.courier_id) AS total_couriers,
    COUNT(DISTINCT CASE WHEN c.status = 'available' THEN c.courier_id END) AS available_couriers,
    -- Статистика по заказам
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'pending' THEN o.order_id END) AS pending_orders,
    COUNT(DISTINCT CASE WHEN o.status IN ('assigned', 'picked_up', 'in_transit') THEN o.order_id END) AS active_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'delivered' THEN o.order_id END) AS delivered_orders,
    -- Финансовые показатели
    ROUND(SUM(CASE WHEN o.status = 'delivered' AND o.payment_status = 'paid' THEN o.delivery_cost ELSE 0 END), 2) AS total_revenue,
    ROUND(AVG(o.delivery_cost), 2) AS avg_order_cost,
    -- Средняя дистанция
    ROUND(AVG(o.distance_km), 2) AS avg_distance_km
FROM warehouses w
         LEFT JOIN couriers c ON w.warehouse_id = c.base_warehouse_id
         LEFT JOIN orders o ON w.warehouse_id = o.warehouse_id
GROUP BY
    w.warehouse_id,
    w.name,
    w.city,
    w.address
ORDER BY total_orders DESC;
