from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    segment: Mapped[str] = mapped_column(String(40))


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    sku: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(80))
    unit_price_cents: Mapped[int] = mapped_column()
    internal_cost_cents: Mapped[int] = mapped_column()
    active: Mapped[bool] = mapped_column(default=True)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(40))
    approval_status: Mapped[str] = mapped_column(String(40), default="not_required")
    total_cents: Mapped[int] = mapped_column()
    created_on: Mapped[date] = mapped_column(Date)


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id", name="uq_order_product"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    quantity: Mapped[int] = mapped_column()
    unit_price_cents: Mapped[int] = mapped_column()


class ReturnRequest(Base):
    __tablename__ = "return_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    reason: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(40))
    refund_cents: Mapped[int] = mapped_column()


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True
    )
    order_id: Mapped[str | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    subject: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(40))


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    document_type: Mapped[str] = mapped_column(String(80))
    content: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(default=True)


class SalesRecord(Base):
    __tablename__ = "sales_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    sales_date: Mapped[date] = mapped_column(Date)
    units_sold: Mapped[int] = mapped_column()
    revenue_cents: Mapped[int] = mapped_column()


class InventoryRecord(Base):
    __tablename__ = "inventory_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    warehouse: Mapped[str] = mapped_column(String(80))
    quantity_on_hand: Mapped[int] = mapped_column()
    reorder_point: Mapped[int] = mapped_column()


class MarginRecord(Base):
    __tablename__ = "margin_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    period: Mapped[str] = mapped_column(String(20))
    gross_margin_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))


class MarketSample(Base):
    __tablename__ = "market_samples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    competitor: Mapped[str] = mapped_column(String(120))
    market_segment: Mapped[str] = mapped_column(String(80))
    observation: Mapped[str] = mapped_column(Text)
    source_label: Mapped[str] = mapped_column(String(160))
