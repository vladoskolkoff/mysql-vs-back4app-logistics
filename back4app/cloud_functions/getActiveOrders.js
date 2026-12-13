Parse.Cloud.define("getActiveOrders", async (request) => {
  const query = new Parse.Query("Order");

  // Фильтр по статусу
  query.containedIn("status", [
    "pending",
    "assigned",
    "picked_up",
    "in_transit",
  ]);

  // Включить связанные объекты
  query.include("courier");
  query.include("warehouse");

  // Сортировка
  query.descending("priority");
  query.ascending("scheduledDelivery");

  // Ограничение
  query.limit(request.params.limit || 10);

  try {
    const results = await query.find({ useMasterKey: true });

    return results.map((order) => ({
      id: order.id,
      orderNumber: order.get("orderNumber"),
      customerName: order.get("customerName"),
      status: order.get("status"),
      priority: order.get("priority"),
      deliveryAddress: order.get("deliveryAddress"),
      deliveryCost: order.get("deliveryCost"),
      courierName: order.get("courier")
        ? `${order.get("courier").get("firstName")} ${order.get("courier").get("lastName")}`
        : null,
    }));
  } catch (error) {
    throw new Parse.Error(Parse.Error.INTERNAL_SERVER_ERROR, error.message);
  }
});
