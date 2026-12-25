from app.db.session import SessionLocal, create_database
from app.models.enterprise import (
    Customer,
    InventoryRecord,
    MarginRecord,
    MarketSample,
    Order,
    OrderItem,
    Policy,
    Product,
    ReturnRequest,
    SalesRecord,
    SupportTicket,
)

EXPECTED_MINIMUMS = {
    "customers": (Customer, 3),
    "products": (Product, 3),
    "orders": (Order, 3),
    "order_items": (OrderItem, 4),
    "returns": (ReturnRequest, 2),
    "tickets": (SupportTicket, 2),
    "policies": (Policy, 3),
    "sales": (SalesRecord, 3),
    "inventory": (InventoryRecord, 3),
    "margins": (MarginRecord, 3),
    "market_samples": (MarketSample, 2),
}


def run_preflight() -> dict:
    create_database()
    checks: dict[str, bool] = {}
    counts: dict[str, int] = {}

    with SessionLocal() as db:
        for name, (model, minimum) in EXPECTED_MINIMUMS.items():
            count = db.query(model).count()
            counts[name] = count
            checks[name] = count >= minimum

    checks["database"] = all(checks.values())
    return {
        "ready": all(checks.values()),
        "checks": checks,
        "counts": counts,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(run_preflight(), indent=2))
