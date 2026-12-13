Parse.Cloud.define("calculateDeliveryCost", async (request) => {
  const { distanceKm, weightKg, volumeM3, priority } = request.params;

  try {
    // Получить правило ценообразования
    const priceQuery = new Parse.Query("PricingRule");
    priceQuery.equalTo("priorityType", priority);
    priceQuery.equalTo("active", true);
    const priceRule = await priceQuery.first({ useMasterKey: true });

    if (!priceRule) {
      throw new Parse.Error(
        Parse.Error.OBJECT_NOT_FOUND,
        "Pricing rule not found",
      );
    }

    // Расчет стоимости
    const basePrice = priceRule.get("basePrice");
    const pricePerKm = priceRule.get("pricePerKm");
    const pricePerKg = priceRule.get("pricePerKg");
    const pricePerM3 = priceRule.get("pricePerM3") || 0;
    const minPrice = priceRule.get("minPrice");
    const maxPrice = priceRule.get("maxPrice");

    let calculatedCost =
      basePrice +
      distanceKm * pricePerKm +
      weightKg * pricePerKg +
      (volumeM3 || 0) * pricePerM3;

    // Применить минимум и максимум
    calculatedCost = Math.max(minPrice, Math.min(maxPrice, calculatedCost));

    return {
      cost: Math.round(calculatedCost * 100) / 100,
      breakdown: {
        basePrice: basePrice,
        distanceCost: distanceKm * pricePerKm,
        weightCost: weightKg * pricePerKg,
        volumeCost: (volumeM3 || 0) * pricePerM3,
      },
    };
  } catch (error) {
    throw new Parse.Error(Parse.Error.INTERNAL_SERVER_ERROR, error.message);
  }
});
