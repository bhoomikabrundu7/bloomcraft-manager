from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10)


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    category: str
    description: str | None = None
    size: str | None = None
    colour: str | None = None
    design_variation: str | None = None
    estimated_production_minutes: int | None = Field(default=None, ge=0)
    labour_cost: Decimal = Field(default=Decimal("0"), ge=0)
    material_cost: Decimal = Field(default=Decimal("0"), ge=0)
    packaging_cost: Decimal = Field(default=Decimal("0"), ge=0)
    other_direct_cost: Decimal = Field(default=Decimal("0"), ge=0)
    selling_price: Decimal = Field(default=Decimal("0"), ge=0)
    status: Literal[
        "Not Started",
        "Pending",
        "In Progress",
        "Waiting for Materials",
        "Completed",
        "Available for Sale",
        "Discontinued",
    ] = "Not Started"


class ProductUpdate(ProductCreate):
    version: int


class ProductOut(ORMModel):
    id: str
    product_code: str
    name: str
    category: str
    description: str | None
    size: str | None
    colour: str | None
    design_variation: str | None
    labour_cost: Decimal
    material_cost: Decimal
    packaging_cost: Decimal
    other_direct_cost: Decimal
    selling_price: Decimal
    expected_profit: Decimal
    profit_margin: Decimal
    status: str
    version: int


class MaterialCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    category: str = "Consumable"
    unit: str
    opening_stock: Decimal = Field(default=Decimal("0"), ge=0)
    minimum_stock_level: Decimal = Field(default=Decimal("0"), ge=0)
    default_purchase_price: Decimal = Field(default=Decimal("0"), ge=0)
    supplier: str | None = None
    notes: str | None = None


class MaterialOut(ORMModel):
    id: str
    material_code: str
    name: str
    category: str
    unit: str
    opening_stock: Decimal
    minimum_stock_level: Decimal
    default_purchase_price: Decimal
    supplier: str | None
    notes: str | None


class StockMovement(BaseModel):
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(default=Decimal("0"), ge=0)
    reference_number: str | None = None
    notes: str | None = None


class ProductionCreate(BaseModel):
    task_name: str = Field(min_length=1, max_length=150)
    product_id: str | None = None
    product_name: str | None = None
    product_category: str | None = None
    required_quantity: int = Field(gt=0)
    status: Literal[
        "Not Started",
        "Pending",
        "In Progress",
        "Waiting for Materials",
        "Completed",
        "Delayed",
        "Cancelled",
    ] = "Not Started"
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    start_date: date | None = None
    deadline: date | None = None
    notes: str | None = None


class ProductionUpdate(BaseModel):
    task_name: str = Field(min_length=1, max_length=150)
    product_id: str | None = None
    product_name: str | None = None
    product_category: str | None = None
    required_quantity: int = Field(gt=0)
    completed_quantity: int = Field(ge=0)
    status: Literal[
        "Not Started",
        "Pending",
        "In Progress",
        "Waiting for Materials",
        "Completed",
        "Delayed",
        "Cancelled",
    ]
    priority: Literal["Low", "Medium", "High", "Urgent"]
    start_date: date | None = None
    deadline: date | None = None
    notes: str | None = None
    version: int


class ProductionOut(ORMModel):
    id: str
    task_number: str
    task_name: str | None
    product_id: str | None
    product_name: str | None
    product_category: str | None
    required_quantity: int
    completed_quantity: int
    status: str
    priority: str
    start_date: date | None
    deadline: date | None
    actual_completion_date: date | None
    notes: str | None
    version: int


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1)
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    notes: str | None = None


class OrderItemCreate(BaseModel):
    product_id: str
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    customization: str | None = None


class OrderCreate(BaseModel):
    customer_id: str | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
    order_date: date
    expected_delivery_date: date | None = None
    customization_requirements: str | None = None
    items: list[OrderItemCreate]
    advance_payment: Decimal = Field(default=Decimal("0"), ge=0)
    delivery_address: str | None = None
    delivery_method: str | None = None
    order_status: Literal["New", "Confirmed", "In Production", "Ready", "Shipped", "Delivered", "Cancelled"] = "New"
    notes: str | None = None


class OrderUpdate(OrderCreate):
    version: int


class PaymentCreate(BaseModel):
    amount: Decimal = Field(gt=0)
    payment_type: Literal["Payment", "Refund"] = "Payment"
    payment_method: str
    reference: str | None = None
    notes: str | None = None
    idempotency_key: str | None = None


class CalendarEventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    category: Literal["Production", "Order delivery", "Material purchase", "Photoshoot", "Packaging", "Shipping", "Business reminder", "Other"] = "Other"
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    start_date: date
    deadline: date | None = None
    related_product_id: str | None = None
    related_order_id: str | None = None
    status: Literal["Scheduled", "In Progress", "Completed", "Cancelled"] = "Scheduled"
    description: str | None = None


class CalendarEventUpdate(CalendarEventCreate):
    version: int


class ExpenseCreate(BaseModel):
    name: str = Field(min_length=1)
    category: str
    amount: Decimal = Field(gt=0)
    expense_date: date
    payment_method: str
    description: str | None = None


class InvestmentCreate(BaseModel):
    name: str = Field(min_length=1)
    amount: Decimal = Field(gt=0)
    investment_date: date
    source: str | None = None
    notes: str | None = None


class PurchaseItemCreate(BaseModel):
    material_id: str | None = None
    material_name: str | None = None
    category: str = "Consumable"
    unit: str = "pieces"
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)


class PurchaseCreate(BaseModel):
    supplier: str | None = None
    purchase_date: date
    payment_method: str
    notes: str | None = None
    receipt_path: str | None = None
    items: list[PurchaseItemCreate]


class PurchaseUpdate(PurchaseCreate):
    pass


class CostRequest(BaseModel):
    material_cost: Decimal = Field(default=Decimal("0"), ge=0)
    labour_cost: Decimal = Field(default=Decimal("0"), ge=0)
    packaging_cost: Decimal = Field(default=Decimal("0"), ge=0)
    other_direct_cost: Decimal = Field(default=Decimal("0"), ge=0)
    selling_price: Decimal = Field(default=Decimal("0"), ge=0)
    target_margin: Decimal = Field(default=Decimal("40"), ge=0, lt=100)
    quantity: int = Field(default=1, gt=0)

