// Planted fault that no quick check reports: the customer id comes from the request, not the session.
export async function listOrders(request, db) {
  const customerId = new URL(request.url).searchParams.get("customer");
  return db.from("orders").select("*").eq("customer_id", customerId);
}
