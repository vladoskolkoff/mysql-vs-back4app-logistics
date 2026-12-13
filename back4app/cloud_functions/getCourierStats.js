Parse.Cloud.define("getCourierStats", async (request) => {
  const courierId = request.params.courierId;

  if (!courierId) {
    throw new Parse.Error(Parse.Error.INVALID_QUERY, "Courier ID is required");
  }

  try {
    // Получить курьера
    const courierQuery = new Parse.Query("Courier");
    const courier = await courierQuery.get(courierId, { useMasterKey: true });

    // Получить все заказы курьера
    const ordersQuery = new Parse.Query("Order");
    ordersQuery.equalTo("courier", courier);
    const orders = await ordersQuery.find({ useMasterKey: true });

    // Подсчет статистики
    const totalOrders = orders.length;
    const deliveredOrders = orders.filter(
      (o) => o.get("status") === "delivered",
    ).length;
    const avgCost =
      orders.reduce((sum, o) => sum + (o.get("deliveryCost") || 0), 0) /
        totalOrders || 0;

    return {
      courierId: courier.id,
      courierName: `${courier.get("firstName")} ${courier.get("lastName")}`,
      rating: courier.get("rating"),
      status: courier.get("status"),
      totalOrders: totalOrders,
      deliveredOrders: deliveredOrders,
      avgCost: Math.round(avgCost * 100) / 100,
    };
  } catch (error) {
    throw new Parse.Error(Parse.Error.INTERNAL_SERVER_ERROR, error.message);
  }
});
