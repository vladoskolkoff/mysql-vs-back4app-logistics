Parse.Cloud.define("createOrderWithTracking", async (request) => {
  const orderData = request.params;

  try {
    // Создать заказ
    const Order = Parse.Object.extend("Order");
    const order = new Order();

    order.set("orderNumber", orderData.orderNumber);
    order.set("customerName", orderData.customerName);
    order.set("customerPhone", orderData.customerPhone);
    order.set("pickupAddress", orderData.pickupAddress);
    order.set("deliveryAddress", orderData.deliveryAddress);
    order.set("distanceKm", orderData.distanceKm);
    order.set("status", "pending");
    order.set("priority", orderData.priority);
    order.set("totalWeightKg", orderData.totalWeightKg);
    order.set("deliveryCost", orderData.deliveryCost);
    order.set("paymentStatus", "unpaid");

    if (orderData.warehouseId) {
      const Warehouse = Parse.Object.extend("Warehouse");
      const warehouse = new Warehouse();
      warehouse.id = orderData.warehouseId;
      order.set("warehouse", warehouse);
    }

    if (orderData.scheduledDelivery) {
      order.set("scheduledDelivery", new Date(orderData.scheduledDelivery));
    }

    await order.save(null, { useMasterKey: true });

    // Создать событие трекинга
    const TrackingEvent = Parse.Object.extend("TrackingEvent");
    const event = new TrackingEvent();
    event.set("order", order);
    event.set("eventType", "created");
    event.set("statusDescription", "Заказ создан и принят в обработку");

    await event.save(null, { useMasterKey: true });

    return {
      success: true,
      orderId: order.id,
      orderNumber: order.get("orderNumber"),
    };
  } catch (error) {
    throw new Parse.Error(Parse.Error.INTERNAL_SERVER_ERROR, error.message);
  }
});
