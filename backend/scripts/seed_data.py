from datetime import date
from decimal import Decimal
from pathlib import Path

from app.auth.security import hash_password
from app.db.session import SessionLocal, create_database
from app.models.auth import User, UserRole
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

PROJECT_ROOT = Path(__file__).resolve().parents[2]
POLICY_DIR = PROJECT_ROOT / "data" / "policies"


def _read_policy(filename: str) -> str:
    path = POLICY_DIR / filename
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def seed_database(reset: bool = False) -> dict[str, int]:
    create_database()

    with SessionLocal() as db:
        if reset:
            for model in (
                MarginRecord,
                InventoryRecord,
                SalesRecord,
                ReturnRequest,
                SupportTicket,
                OrderItem,
                Order,
                Product,
                Customer,
                Policy,
                MarketSample,
            ):
                db.query(model).delete()

        employee = db.get(User, "seed-employee-001")
        if employee is None:
            db.add(
                User(
                    id="seed-employee-001",
                    email="employee@northpeak.local",
                    display_name="NorthPeak Employee",
                    password_hash=hash_password("DemoPassword!123"),
                    role=UserRole.EMPLOYEE.value,
                    is_active=True,
                )
            )

        approver = db.get(User, "seed-approver-001")
        if approver is None:
            db.add(
                User(
                    id="seed-approver-001",
                    email="approver@northpeak.local",
                    display_name="NorthPeak Approver",
                    password_hash=hash_password("DemoPassword!123"),
                    role=UserRole.APPROVER.value,
                    is_active=True,
                )
            )

        customers = (
            Customer(
                id="CUST-1001",
                name="Maya Chen",
                email="maya.chen@example.com",
                segment="outdoor",
            ),
            Customer(
                id="CUST-1002",
                name="Jordan Williams",
                email="jordan.williams@example.com",
                segment="apparel",
            ),
            Customer(
                id="CUST-1003",
                name="Priya Shah",
                email="priya.shah@example.com",
                segment="hiking",
            ),
        )
        for customer in customers:
            if db.get(Customer, customer.id) is None:
                db.add(customer)

        products = (
            Product(
                id="PROD-ALPINE-JACKET",
                sku="NP-APP-1001",
                name="Alpine Shell Jacket",
                category="apparel",
                unit_price_cents=24900,
                internal_cost_cents=11800,
                active=True,
            ),
            Product(
                id="PROD-TRAIL-BOOT",
                sku="NP-FTW-2002",
                name="Trail Pro Boot",
                category="footwear",
                unit_price_cents=18900,
                internal_cost_cents=8200,
                active=True,
            ),
            Product(
                id="PROD-DAYPACK",
                sku="NP-GEAR-3003",
                name="North Peak Daypack",
                category="gear",
                unit_price_cents=12900,
                internal_cost_cents=6100,
                active=True,
            ),
        )
        for product in products:
            if db.get(Product, product.id) is None:
                db.add(product)

        orders = (
            Order(
                id="ORD-1001",
                customer_id="CUST-1001",
                status="shipped",
                approval_status="not_required",
                total_cents=24900,
                created_on=date(2026, 11, 12),
            ),
            Order(
                id="ORD-1002",
                customer_id="CUST-1002",
                status="processing",
                approval_status="not_required",
                total_cents=37800,
                created_on=date(2026, 12, 2),
            ),
            Order(
                id="ORD-1003",
                customer_id="CUST-1003",
                status="delivered",
                approval_status="not_required",
                total_cents=31800,
                created_on=date(2026, 10, 20),
            ),
        )
        for order in orders:
            if db.get(Order, order.id) is None:
                db.add(order)

        order_items = (
            OrderItem(order_id="ORD-1001", product_id="PROD-ALPINE-JACKET", quantity=1, unit_price_cents=24900),
            OrderItem(order_id="ORD-1002", product_id="PROD-TRAIL-BOOT", quantity=2, unit_price_cents=18900),
            OrderItem(order_id="ORD-1003", product_id="PROD-DAYPACK", quantity=1, unit_price_cents=12900),
            OrderItem(order_id="ORD-1003", product_id="PROD-TRAIL-BOOT", quantity=1, unit_price_cents=18900),
        )
        for item in order_items:
            existing = db.query(OrderItem).where(
                OrderItem.order_id == item.order_id,
                OrderItem.product_id == item.product_id,
            ).first()
            if existing is None:
                db.add(item)

        returns = (
            ReturnRequest(id="RET-1001", order_id="ORD-1003", reason="wrong size", status="pending", refund_cents=18900),
            ReturnRequest(id="RET-1002", order_id="ORD-1001", reason="not needed", status="approved", refund_cents=24900),
        )
        for return_request in returns:
            if db.get(ReturnRequest, return_request.id) is None:
                db.add(return_request)

        tickets = (
            SupportTicket(id="TKT-1001", customer_id="CUST-1001", order_id="ORD-1001", subject="Delivery status", status="resolved"),
            SupportTicket(id="TKT-1002", customer_id="CUST-1003", order_id="ORD-1003", subject="Size exchange", status="open"),
        )
        for ticket in tickets:
            if db.get(SupportTicket, ticket.id) is None:
                db.add(ticket)

        policies = (
            Policy(id="POL-RETURN", title="NorthPeak Return Policy", document_type="return", content=_read_policy("return-policy.md"), active=True),
            Policy(id="POL-REFUND", title="NorthPeak Refund Policy", document_type="refund", content=_read_policy("refund-policy.md"), active=True),
            Policy(id="POL-SUPPORT", title="NorthPeak Support Policy", document_type="support", content=_read_policy("support-policy.md"), active=True),
        )
        for policy in policies:
            existing = db.get(Policy, policy.id)
            if existing is None:
                db.add(policy)
            else:
                existing.content = policy.content

        sales = (
            SalesRecord(id="SALE-1001", product_id="PROD-ALPINE-JACKET", sales_date=date(2026, 12, 1), units_sold=42, revenue_cents=1045800),
            SalesRecord(id="SALE-1002", product_id="PROD-TRAIL-BOOT", sales_date=date(2026, 12, 1), units_sold=35, revenue_cents=661500),
            SalesRecord(id="SALE-1003", product_id="PROD-DAYPACK", sales_date=date(2026, 12, 1), units_sold=51, revenue_cents=657900),
        )
        for record in sales:
            if db.get(SalesRecord, record.id) is None:
                db.add(record)

        inventory = (
            InventoryRecord(id="INV-1001", product_id="PROD-ALPINE-JACKET", warehouse="Seattle", quantity_on_hand=18, reorder_point=25),
            InventoryRecord(id="INV-1002", product_id="PROD-TRAIL-BOOT", warehouse="Denver", quantity_on_hand=64, reorder_point=30),
            InventoryRecord(id="INV-1003", product_id="PROD-DAYPACK", warehouse="Seattle", quantity_on_hand=12, reorder_point=20),
        )
        for record in inventory:
            if db.get(InventoryRecord, record.id) is None:
                db.add(record)

        margins = (
            MarginRecord(id="MARGIN-1001", product_id="PROD-ALPINE-JACKET", period="2026-12", gross_margin_pct=Decimal("52.61")),
            MarginRecord(id="MARGIN-1002", product_id="PROD-TRAIL-BOOT", period="2026-12", gross_margin_pct=Decimal("56.61")),
            MarginRecord(id="MARGIN-1003", product_id="PROD-DAYPACK", period="2026-12", gross_margin_pct=Decimal("52.71")),
        )
        for record in margins:
            if db.get(MarginRecord, record.id) is None:
                db.add(record)

        market = (
            MarketSample(id="MARKET-1001", competitor="EverPeak", market_segment="outdoor apparel", observation="Competitor offers a 20% winter bundle promotion.", source_label="Competitor catalog sample"),
            MarketSample(id="MARKET-1002", competitor="TrailForge", market_segment="footwear", observation="Competitor emphasizes waterproof trail footwear and extended trials.", source_label="Market research sample"),
        )
        for record in market:
            if db.get(MarketSample, record.id) is None:
                db.add(record)

        db.commit()

        return {
            "users": db.query(User).count(),
            "customers": db.query(Customer).count(),
            "products": db.query(Product).count(),
            "orders": db.query(Order).count(),
            "order_items": db.query(OrderItem).count(),
            "returns": db.query(ReturnRequest).count(),
            "tickets": db.query(SupportTicket).count(),
            "policies": db.query(Policy).count(),
            "sales": db.query(SalesRecord).count(),
            "inventory": db.query(InventoryRecord).count(),
            "margins": db.query(MarginRecord).count(),
            "market_samples": db.query(MarketSample).count(),
        }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Seed NorthPeak deterministic data")
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    print(seed_database(reset=args.reset))
