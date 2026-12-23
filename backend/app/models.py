from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def uuid_pk() -> str:
    return str(uuid4())


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(30), default="owner")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    product_code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(40))
    description: Mapped[Optional[str]] = mapped_column(Text)
    image_path: Mapped[Optional[str]] = mapped_column(String(500))
    size: Mapped[Optional[str]] = mapped_column(String(100))
    colour: Mapped[Optional[str]] = mapped_column(String(100))
    design_variation: Mapped[Optional[str]] = mapped_column(String(150))
    estimated_production_minutes: Mapped[Optional[int]] = mapped_column(Integer)
    actual_production_minutes: Mapped[Optional[int]] = mapped_column(Integer)
    labour_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    packaging_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    other_direct_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    material_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    expected_profit: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    profit_margin: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0"))
    status: Mapped[str] = mapped_column(String(30), default="Idea")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    material_requirements: Mapped[list["ProductMaterialRequirement"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class Material(Base):
    __tablename__ = "materials"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    material_code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(40), default="Consumable")
    unit: Mapped[str] = mapped_column(String(30))
    opening_stock: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0"))
    minimum_stock_level: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0"))
    default_purchase_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=Decimal("0"))
    supplier: Mapped[Optional[str]] = mapped_column(String(150))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProductMaterialRequirement(Base):
    __tablename__ = "product_material_requirements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    material_id: Mapped[str] = mapped_column(ForeignKey("materials.id"))
    quantity_per_unit: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    product: Mapped[Product] = relationship(back_populates="material_requirements")
    material: Mapped[Material] = relationship()


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    material_id: Mapped[str] = mapped_column(ForeignKey("materials.id"))
    movement_type: Mapped[str] = mapped_column(String(30))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=Decimal("0"))
    source_type: Mapped[str] = mapped_column(String(30))
    source_id: Mapped[Optional[str]] = mapped_column(String(36))
    reference_number: Mapped[Optional[str]] = mapped_column(String(100))
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    reversal_of_id: Mapped[Optional[str]] = mapped_column(ForeignKey("inventory_movements.id"))
    created_by_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"))


class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    purchase_number: Mapped[str] = mapped_column(String(40), unique=True)
    supplier: Mapped[Optional[str]] = mapped_column(String(150))
    purchase_date: Mapped[date] = mapped_column(Date)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    payment_method: Mapped[str] = mapped_column(String(30))
    receipt_path: Mapped[Optional[str]] = mapped_column(String(500))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PurchaseItem(Base):
    __tablename__ = "purchase_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    purchase_id: Mapped[str] = mapped_column(ForeignKey("purchases.id", ondelete="CASCADE"))
    material_id: Mapped[str] = mapped_column(ForeignKey("materials.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class Equipment(Base):
    __tablename__ = "equipment"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    equipment_code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    purchase_date: Mapped[Optional[date]] = mapped_column(Date)
    purchase_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    condition: Mapped[str] = mapped_column(String(30), default="Good")
    notes: Mapped[Optional[str]] = mapped_column(Text)


class ProductionTask(Base):
    __tablename__ = "production_tasks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    task_number: Mapped[str] = mapped_column(String(40), unique=True)
    task_name: Mapped[Optional[str]] = mapped_column(String(150))
    product_id: Mapped[Optional[str]] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[Optional[str]] = mapped_column(String(150))
    product_category: Mapped[Optional[str]] = mapped_column(String(40))
    order_id: Mapped[Optional[str]] = mapped_column(ForeignKey("orders.id"))
    required_quantity: Mapped[int] = mapped_column(Integer)
    completed_quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Not started")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    deadline: Mapped[Optional[date]] = mapped_column(Date)
    actual_completion_date: Mapped[Optional[date]] = mapped_column(Date)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    name: Mapped[str] = mapped_column(String(150))
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    email: Mapped[Optional[str]] = mapped_column(String(255))
    address: Mapped[Optional[str]] = mapped_column(Text)
    notes: Mapped[Optional[str]] = mapped_column(Text)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    order_number: Mapped[str] = mapped_column(String(40), unique=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"))
    order_date: Mapped[date] = mapped_column(Date)
    expected_delivery_date: Mapped[Optional[date]] = mapped_column(Date)
    customization_requirements: Mapped[Optional[str]] = mapped_column(Text)
    delivery_address: Mapped[Optional[str]] = mapped_column(Text)
    delivery_method: Mapped[Optional[str]] = mapped_column(String(50))
    total_value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    advance_payment: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    payment_status: Mapped[str] = mapped_column(String(30), default="Unpaid")
    order_status: Mapped[str] = mapped_column(String(30), default="New")
    notes: Mapped[Optional[str]] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    customization: Mapped[Optional[str]] = mapped_column(Text)


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    payment_type: Mapped[str] = mapped_column(String(30))
    payment_method: Mapped[str] = mapped_column(String(30))
    paid_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reference: Mapped[Optional[str]] = mapped_column(String(100))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(100), unique=True)


class Sale(Base):
    __tablename__ = "sales"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    sale_number: Mapped[str] = mapped_column(String(40), unique=True)
    order_id: Mapped[Optional[str]] = mapped_column(ForeignKey("orders.id"))
    sale_date: Mapped[date] = mapped_column(Date)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    net_revenue: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cost_of_goods_sold: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    profit: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))


class Investment(Base):
    __tablename__ = "investments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    investment_number: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    investment_date: Mapped[date] = mapped_column(Date)
    source: Mapped[Optional[str]] = mapped_column(String(100))
    notes: Mapped[Optional[str]] = mapped_column(Text)


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    expense_number: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(40))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    expense_date: Mapped[date] = mapped_column(Date)
    payment_method: Mapped[str] = mapped_column(String(30))
    description: Mapped[Optional[str]] = mapped_column(Text)
    receipt_path: Mapped[Optional[str]] = mapped_column(String(500))
    source_type: Mapped[str] = mapped_column(String(30), default="Manual")
    source_id: Mapped[Optional[str]] = mapped_column(String(36))
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    actor_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[str] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(30))
    changes_json: Mapped[str] = mapped_column(Text)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    title: Mapped[str] = mapped_column(String(150))
    event_type: Mapped[str] = mapped_column(String(30))
    category: Mapped[str] = mapped_column(String(40), default="Other")
    priority: Mapped[str] = mapped_column(String(20), default="Medium")
    source_type: Mapped[str] = mapped_column(String(30))
    source_id: Mapped[str] = mapped_column(String(36))
    related_product_id: Mapped[Optional[str]] = mapped_column(ForeignKey("products.id"))
    related_order_id: Mapped[Optional[str]] = mapped_column(ForeignKey("orders.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(30), default="Scheduled")
    notes: Mapped[Optional[str]] = mapped_column(Text)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    version: Mapped[int] = mapped_column(Integer, default=1)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_pk)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

