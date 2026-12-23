from __future__ import annotations

import csv
import io
import json
import sqlite3
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo
from uuid import uuid4

from fastapi import Cookie, Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session
from openpyxl import Workbook

from .config import settings
from .db import Base, engine, get_db
from .models import (
    AuditLog,
    CalendarEvent,
    Customer,
    Equipment,
    Expense,
    Investment,
    InventoryMovement,
    Material,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductionTask,
    Purchase,
    PurchaseItem,
    RefreshToken,
    Sale,
    Setting,
    User,
)
from .schemas import (
    CostRequest,
    CustomerCreate,
    ExpenseCreate,
    InvestmentCreate,
    LoginRequest,
    MaterialCreate,
    OrderCreate,
    PasswordChange,
    PaymentCreate,
    CalendarEventCreate,
    CalendarEventUpdate,
    ProductCreate,
    ProductUpdate,
    ProductionCreate,
    ProductionUpdate,
    PurchaseCreate,
    PurchaseUpdate,
    OrderUpdate,
    StockMovement,
    TokenResponse,
)
from .security import create_access_token, create_refresh_token, decode_token, hash_password, hash_refresh_token, verify_password

app = FastAPI(title=settings.app_name, version="1.0.0")
Path("uploads").mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
allowed_origins = settings.allowed_origin_list
cors_options = {
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"],
}
if "*" in allowed_origins:
    cors_options["allow_origin_regex"] = ".*"
else:
    cors_options["allow_origins"] = allowed_origins
app.add_middleware(
    CORSMiddleware,
    **cors_options,
)


@app.get("/health")
def health():
    return {"status": "ok"}


def serial(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def ensure_schema_migrations():
    if not settings.database_url.startswith("sqlite"):
        return
    inspector = inspect(engine)
    product_columns = {column["name"] for column in inspector.get_columns("products")}
    task_columns = {column["name"] for column in inspector.get_columns("production_tasks")}
    purchase_columns = {column["name"] for column in inspector.get_columns("purchases")}
    order_columns = {column["name"] for column in inspector.get_columns("orders")}
    payment_columns = {column["name"] for column in inspector.get_columns("payments")}
    calendar_columns = {column["name"] for column in inspector.get_columns("calendar_events")}
    with engine.begin() as connection:
        additions = {
            "material_cost": "NUMERIC(12,2) NOT NULL DEFAULT 0",
            "expected_profit": "NUMERIC(12,2) NOT NULL DEFAULT 0",
            "profit_margin": "NUMERIC(6,2) NOT NULL DEFAULT 0",
        }
        for name, definition in additions.items():
            if name not in product_columns:
                connection.exec_driver_sql(f"ALTER TABLE products ADD COLUMN {name} {definition}")
        if "task_name" not in task_columns:
            connection.exec_driver_sql("ALTER TABLE production_tasks ADD COLUMN task_name VARCHAR(150)")
        if "product_category" not in task_columns:
            connection.exec_driver_sql("ALTER TABLE production_tasks ADD COLUMN product_category VARCHAR(40)")
        if "deleted_at" not in purchase_columns:
            connection.exec_driver_sql("ALTER TABLE purchases ADD COLUMN deleted_at DATETIME")
        if "order_id" not in task_columns:
            connection.exec_driver_sql("ALTER TABLE production_tasks ADD COLUMN order_id VARCHAR(36)")
        order_additions = {
            "delivery_address": "TEXT",
            "delivery_method": "VARCHAR(50)",
            "version": "INTEGER NOT NULL DEFAULT 1",
            "deleted_at": "DATETIME",
        }
        for name, definition in order_additions.items():
            if name not in order_columns:
                connection.exec_driver_sql(f"ALTER TABLE orders ADD COLUMN {name} {definition}")
        if "idempotency_key" not in payment_columns:
            connection.exec_driver_sql("ALTER TABLE payments ADD COLUMN idempotency_key VARCHAR(100)")
        calendar_additions = {
            "category": "VARCHAR(40) NOT NULL DEFAULT 'Other'",
            "priority": "VARCHAR(20) NOT NULL DEFAULT 'Medium'",
            "related_product_id": "VARCHAR(36)",
            "related_order_id": "VARCHAR(36)",
            "completed_at": "DATETIME",
            "version": "INTEGER NOT NULL DEFAULT 1",
            "deleted_at": "DATETIME",
        }
        for name, definition in calendar_additions.items():
            if name not in calendar_columns:
                connection.exec_driver_sql(f"ALTER TABLE calendar_events ADD COLUMN {name} {definition}")

        connection.exec_driver_sql(
            "UPDATE products SET expected_profit = "
            "COALESCE(selling_price,0)-COALESCE(material_cost,0)-COALESCE(labour_cost,0)"
            "-COALESCE(packaging_cost,0)-COALESCE(other_direct_cost,0)"
        )
        connection.exec_driver_sql(
            "UPDATE products SET profit_margin = "
            "CASE WHEN COALESCE(selling_price,0)>0 "
            "THEN (expected_profit/selling_price)*100 ELSE 0 END"
        )
        connection.exec_driver_sql(
            "UPDATE production_tasks SET task_name = "
            "COALESCE((SELECT name FROM products WHERE products.id=production_tasks.product_id), "
            "product_name, task_number) "
            "WHERE task_name IS NULL OR task_name='' OR task_name=task_number"
        )
        connection.exec_driver_sql(
            "UPDATE production_tasks SET product_category = "
            "(SELECT category FROM products WHERE products.id=production_tasks.product_id) "
            "WHERE product_category IS NULL"
        )
        connection.exec_driver_sql(
            "UPDATE production_tasks SET product_category='Bouquets' "
            "WHERE product_category IS NULL AND product_name IS NOT NULL"
        )
        connection.exec_driver_sql(
            "UPDATE production_tasks SET status='Not Started' WHERE status='Not started'"
        )
        connection.exec_driver_sql(
            "UPDATE production_tasks SET priority='Medium' WHERE priority='Normal'"
        )
        connection.exec_driver_sql(
            "UPDATE orders SET payment_status='Fully Paid' WHERE payment_status='Paid'"
        )
        connection.exec_driver_sql(
            "UPDATE orders SET payment_status='Partially Paid' WHERE payment_status='Partially paid'"
        )
        connection.exec_driver_sql(
            "UPDATE orders SET order_status='In Production' WHERE order_status='In production'"
        )


def audit(db: Session, actor_id: str | None, entity_type: str, entity_id: str, action: str, changes: dict):
    db.add(
        AuditLog(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changes_json=json.dumps(changes, default=serial),
        )
    )


def calculate_product_profit(product: Product) -> tuple[Decimal, Decimal]:
    total_cost = (
        Decimal(product.material_cost)
        + Decimal(product.labour_cost)
        + Decimal(product.packaging_cost)
        + Decimal(product.other_direct_cost)
    )
    expected_profit = Decimal(product.selling_price) - total_cost
    margin = (
        expected_profit / Decimal(product.selling_price) * Decimal("100")
        if Decimal(product.selling_price) > 0
        else Decimal("0")
    )
    return expected_profit, margin


def serialize_product(product: Product) -> dict:
    result = {
        column.name: serial(getattr(product, column.name))
        for column in product.__table__.columns
    }
    expected_profit, margin = calculate_product_profit(product)
    result["expected_profit"] = float(expected_profit)
    result["profit_margin"] = float(margin)
    return result


def serialize_task(task: ProductionTask) -> dict:
    remaining = max(task.required_quantity - task.completed_quantity, 0)
    progress = (
        Decimal(task.completed_quantity) / Decimal(task.required_quantity) * Decimal("100")
        if task.required_quantity > 0
        else Decimal("0")
    )
    overdue = bool(
        task.deadline
        and task.deadline < date.today()
        and task.completed_quantity < task.required_quantity
    )
    return {
        column.name: serial(getattr(task, column.name))
        for column in task.__table__.columns
    } | {
        "remaining_quantity": remaining,
        "progress_percentage": float(progress),
        "overdue": overdue,
    }


def serialize_order(order: Order, db: Session) -> dict:
    customer = db.get(Customer, order.customer_id)
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    payments = db.scalars(
        select(Payment).where(Payment.order_id == order.id).order_by(Payment.paid_at.desc())
    ).all()
    result = {
        column.name: serial(getattr(order, column.name))
        for column in order.__table__.columns
    }
    result["customer_name"] = customer.name if customer else ""
    result["customer_phone"] = customer.phone if customer else ""
    result["outstanding_balance"] = float(max(Decimal(order.total_value) - Decimal(order.amount_paid), 0))
    result["items"] = [
        {
            "id": item.id,
            "product_id": item.product_id,
            "product_name": db.get(Product, item.product_id).name if db.get(Product, item.product_id) else "",
            "quantity": item.quantity,
            "unit_price": float(item.unit_price),
            "line_total": float(item.line_total),
            "customization": item.customization,
        }
        for item in items
    ]
    result["payments"] = [
        {
            "id": payment.id,
            "amount": float(payment.amount),
            "payment_type": payment.payment_type,
            "payment_method": payment.payment_method,
            "paid_at": serial(payment.paid_at),
            "reference": payment.reference,
            "notes": payment.notes,
        }
        for payment in payments
    ]
    return result


def payment_status(order: Order) -> str:
    if Decimal(order.amount_paid) <= 0:
        return "Unpaid"
    if Decimal(order.amount_paid) >= Decimal(order.total_value):
        return "Fully Paid"
    return "Partially Paid"


def serialize_calendar_event(event: CalendarEvent) -> dict:
    return {
        column.name: serial(getattr(event, column.name))
        for column in event.__table__.columns
    }


def next_number(db: Session, model, prefix: str, number_column: str) -> str:
    count = db.scalar(select(func.count()).select_from(model)) or 0
    return f"{prefix}-{count + 1:04d}"


def current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        user_id = decode_token(authorization[7:])
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or unknown user")
    return user


def available_stock(db: Session, material_id: str) -> Decimal:
    material = db.get(Material, material_id)
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    movement_total = db.scalar(
        select(func.coalesce(func.sum(InventoryMovement.quantity), 0)).where(
            InventoryMovement.material_id == material_id
        )
    )
    return Decimal(material.opening_stock) + Decimal(movement_total)


def ensure_stock(db: Session, material_id: str, quantity: Decimal):
    stock = available_stock(db, material_id)
    if stock < quantity:
        raise HTTPException(status_code=409, detail=f"Insufficient stock. Available: {stock}")


def add_movement(
    db: Session,
    material_id: str,
    quantity: Decimal,
    movement_type: str,
    source_type: str,
    source_id: str | None,
    unit_cost: Decimal,
    reference_number: str | None,
    notes: str | None,
    actor_id: str | None,
    reversal_of_id: str | None = None,
) -> InventoryMovement:
    movement = InventoryMovement(
        material_id=material_id,
        movement_type=movement_type,
        quantity=quantity,
        unit_cost=unit_cost,
        source_type=source_type,
        source_id=source_id,
        reference_number=reference_number,
        notes=notes,
        created_by_id=actor_id,
        reversal_of_id=reversal_of_id,
    )
    db.add(movement)
    db.flush()
    return movement


def resolve_material(db: Session, item) -> Material:
    material = db.get(Material, item.material_id) if item.material_id else None
    if item.material_id and not material:
        raise HTTPException(status_code=404, detail="Material not found")
    if not material and item.material_name:
        material = db.scalar(
            select(Material).where(func.lower(Material.name) == item.material_name.lower())
        )
    if not material:
        if not item.material_name:
            raise HTTPException(status_code=422, detail="Material name is required")
        count = db.scalar(select(func.count()).select_from(Material)) or 0
        material = Material(
            material_code=f"MAT-{count + 1:04d}",
            name=item.material_name,
            category=item.category,
            unit=item.unit,
            default_purchase_price=item.unit_cost,
        )
        db.add(material)
        db.flush()
    else:
        if item.material_name:
            material.name = item.material_name
        material.category = item.category
        material.unit = item.unit
        material.default_purchase_price = item.unit_cost
    return material


def purchase_payload(purchase: Purchase, db: Session) -> dict:
    items = []
    for item in db.scalars(
        select(PurchaseItem).where(PurchaseItem.purchase_id == purchase.id)
    ).all():
        material = db.get(Material, item.material_id)
        items.append(
            {
                "id": item.id,
                "material_id": item.material_id,
                "material_name": material.name if material else "",
                "category": material.category if material else "",
                "unit": material.unit if material else "",
                "quantity": float(item.quantity),
                "unit_cost": float(item.unit_cost),
                "line_total": float(item.line_total),
            }
        )
    result = {
        column.name: serial(getattr(purchase, column.name))
        for column in purchase.__table__.columns
    }
    result["items"] = items
    return result


def reverse_purchase_movements(db: Session, purchase_id: str, actor_id: str):
    movements = db.scalars(
        select(InventoryMovement).where(
            InventoryMovement.source_type == "Purchase",
            InventoryMovement.source_id == purchase_id,
            InventoryMovement.movement_type == "Purchase",
        )
    ).all()
    reversed_ids = set(
        db.scalars(
            select(InventoryMovement.reversal_of_id).where(
                InventoryMovement.reversal_of_id.is_not(None)
            )
        ).all()
    )
    for movement in movements:
        if movement.id in reversed_ids:
            continue
        ensure_stock(db, movement.material_id, movement.quantity)
        add_movement(
            db,
            movement.material_id,
            -movement.quantity,
            "Reversal",
            "Reversal",
            purchase_id,
            movement.unit_cost,
            movement.reference_number,
            f"Reversal of purchase movement {movement.id}",
            actor_id,
            movement.id,
        )


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations()
    db = next(get_db())
    try:
        owner = db.scalar(select(User).where(User.email == "bhoomika@brundu7"))
        if not owner:
            owner = User(
                email="bhoomika@brundu7",
                password_hash=hash_password("chaibhoomipadma098!"),
                display_name="BloomCraft Owner",
            )
            db.add(owner)
            db.flush()
        seed_products(db)
        db.commit()
        create_daily_backup()
    finally:
        db.close()


def seed_products(db: Session):
    seeds = [
        ("Greeting cards", "Sunflower card"),
        ("Greeting cards", "Lily card"),
        ("Greeting cards", "Tulip card 1"),
        ("Greeting cards", "Tulip card 2"),
        ("Flower pots", "Sunflower pot"),
        ("Flower pots", "Tulip pot"),
        ("Flower pots", "Daisy pot"),
        ("Keychains", "Santa keychain"),
        ("Keychains", "Strawberry keychain"),
        ("Keychains", "Soccer ball keychain"),
        ("Bouquets", "Lily bouquet"),
        ("Bouquets", "Daisy bouquet"),
    ]
    for category, name in seeds:
        code = f"PRD-{name.upper().replace(' ', '-')}"
        if not db.scalar(select(Product).where(Product.product_code == code)):
            db.add(
                Product(
                    product_code=code,
                    name=name,
                    category=category,
                    status="Completed",
                )
            )
    db.flush()
    planned = [
        ("Lily bouquet", 5, "PLAN-LILY-5", True),
        ("Box bouquet", 1, "PLAN-BOX-1", False),
    ]
    for product_name, quantity, task_number, needs_product in planned:
        if not db.scalar(select(ProductionTask).where(ProductionTask.task_number == task_number)):
            product = db.scalar(select(Product).where(Product.name == product_name))
            if needs_product and not product:
                product = Product(
                    product_code=f"PRD-{product_name.upper().replace(' ', '-')}",
                    name=product_name,
                    category="Bouquets",
                    status="Planned",
                )
                db.add(product)
                db.flush()
            db.add(
                ProductionTask(
                    task_number=task_number,
                    task_name=product_name,
                    product_id=product.id if product else None,
                    product_name=product_name if not product else None,
                    product_category="Bouquets",
                    required_quantity=quantity,
                    completed_quantity=0,
                    status="Not started",
                    priority="Normal",
                    deadline=None,
                )
            )


def create_daily_backup():
    settings.backup_path.mkdir(parents=True, exist_ok=True)
    path = settings.backup_path / f"bloomcraft-{date.today().isoformat()}.db"
    if not path.exists():
        source = Path(settings.database_url.replace("sqlite:///./", ""))
        if source.exists():
            source_connection = sqlite3.connect(source)
            backup_connection = sqlite3.connect(path)
            try:
                source_connection.backup(backup_connection)
            finally:
                backup_connection.close()
                source_connection.close()


@app.post("/api/v1/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    raw, token_hash, expires_at = create_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at))
    db.commit()
    response.set_cookie(
        "bloomcraft_refresh",
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_days * 86400,
        path="/api/v1/auth",
    )
    return TokenResponse(access_token=create_access_token(user.id))


@app.post("/api/v1/auth/refresh", response_model=TokenResponse)
def refresh_access_token(
    response: Response,
    bloomcraft_refresh: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if not bloomcraft_refresh:
        raise HTTPException(status_code=401, detail="Refresh session missing")
    token = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(bloomcraft_refresh),
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > datetime.utcnow(),
        )
    )
    if not token:
        raise HTTPException(status_code=401, detail="Refresh session invalid")
    raw, token_hash, expires_at = create_refresh_token()
    token.revoked_at = datetime.utcnow()
    db.add(RefreshToken(user_id=token.user_id, token_hash=token_hash, expires_at=expires_at))
    db.commit()
    response.set_cookie(
        "bloomcraft_refresh",
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_days * 86400,
        path="/api/v1/auth",
    )
    return TokenResponse(access_token=create_access_token(token.user_id))


@app.post("/api/v1/auth/logout")
def logout(
    response: Response,
    bloomcraft_refresh: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if bloomcraft_refresh:
        token = db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_refresh_token(bloomcraft_refresh)
            )
        )
        if token:
            token.revoked_at = datetime.utcnow()
            db.commit()
    response.delete_cookie("bloomcraft_refresh", path="/api/v1/auth")
    return {"message": "Logged out"}


@app.post("/api/v1/auth/change-password")
def change_password(
    payload: PasswordChange,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password changed"}


@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "display_name": user.display_name, "role": user.role}


@app.get("/api/v1/products")
def products(
    search: str | None = None,
    category: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    stmt = select(Product).where(Product.deleted_at.is_(None))
    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search}%"))
    if category:
        stmt = stmt.where(Product.category == category)
    if status:
        stmt = stmt.where(Product.status == status)
    return [serialize_product(row) for row in db.scalars(stmt.order_by(Product.name)).all()]


@app.post("/api/v1/products", status_code=201)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    count = db.scalar(select(func.count()).select_from(Product)) or 0
    product = Product(**payload.model_dump(), product_code=f"PRD-{count + 1:04d}")
    expected_profit, margin = calculate_product_profit(product)
    product.expected_profit = expected_profit
    product.profit_margin = margin
    db.add(product)
    db.flush()
    audit(db, user.id, "product", product.id, "create", payload.model_dump())
    db.commit()
    return serialize_product(product)


@app.patch("/api/v1/products/{product_id}")
def update_product(
    product_id: str,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if product.version != payload.version:
        raise HTTPException(status_code=409, detail="The product changed. Refresh and retry.")
    changes = payload.model_dump(exclude={"version"})
    for key, value in changes.items():
        setattr(product, key, value)
    expected_profit, margin = calculate_product_profit(product)
    product.expected_profit = expected_profit
    product.profit_margin = margin
    product.version += 1
    audit(db, user.id, "product", product.id, "update", changes)
    db.commit()
    return serialize_product(product)


@app.post("/api/v1/products/{product_id}/image")
async def upload_product_image(
    product_id: str,
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    product = db.get(Product, product_id)
    if not product or product.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Product not found")
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if photo.content_type not in allowed_types:
        raise HTTPException(status_code=422, detail="Photo must be a JPG, PNG, or WEBP")
    content = await photo.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Photo exceeds 5 MB")
    suffix = Path(photo.filename or "").suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=422, detail="Unsupported photo extension")
    upload_dir = Path("uploads/products")
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{suffix}"
    path = upload_dir / filename
    path.write_bytes(content)
    product.image_path = f"/uploads/products/{filename}"
    audit(db, user.id, "product", product.id, "image-upload", {"image_path": product.image_path})
    db.commit()
    return {"image_path": product.image_path}


@app.delete("/api/v1/products/{product_id}")
def delete_product(
    product_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    product.deleted_at = datetime.utcnow()
    audit(db, user.id, "product", product.id, "delete", {})
    db.commit()
    return {"message": "Product deleted"}


@app.get("/api/v1/materials")
def materials(
    search: str | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    stmt = select(Material).where(Material.is_active.is_(True))
    if search:
        stmt = stmt.where(Material.name.ilike(f"%{search}%"))
    rows = db.scalars(stmt.order_by(Material.name)).all()
    return [
        {
            **{column.name: getattr(row, column.name) for column in row.__table__.columns},
            "available_stock": available_stock(db, row.id),
        }
        for row in rows
    ]


@app.post("/api/v1/materials", status_code=201)
def create_material(
    payload: MaterialCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    count = db.scalar(select(func.count()).select_from(Material)) or 0
    material = Material(**payload.model_dump(), material_code=f"MAT-{count + 1:04d}")
    db.add(material)
    db.flush()
    audit(db, user.id, "material", material.id, "create", payload.model_dump())
    db.commit()
    return material


@app.post("/api/v1/materials/{material_id}/stock-in")
def stock_in(
    material_id: str,
    payload: StockMovement,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if not db.get(Material, material_id):
        raise HTTPException(status_code=404, detail="Material not found")
    add_movement(
        db,
        material_id,
        payload.quantity,
        "Purchase",
        "Manual",
        None,
        payload.unit_cost,
        payload.reference_number,
        payload.notes,
        user.id,
    )
    audit(db, user.id, "material", material_id, "stock-in", payload.model_dump())
    db.commit()
    return {"available_stock": available_stock(db, material_id)}


@app.post("/api/v1/materials/{material_id}/stock-out")
def stock_out(
    material_id: str,
    payload: StockMovement,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    ensure_stock(db, material_id, payload.quantity)
    add_movement(
        db,
        material_id,
        -payload.quantity,
        "Usage",
        "Manual",
        None,
        payload.unit_cost,
        payload.reference_number,
        payload.notes,
        user.id,
    )
    audit(db, user.id, "material", material_id, "stock-out", payload.model_dump())
    db.commit()
    return {"available_stock": available_stock(db, material_id)}


@app.get("/api/v1/materials/{material_id}/movements")
def material_movements(
    material_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    return db.scalars(
        select(InventoryMovement)
        .where(InventoryMovement.material_id == material_id)
        .order_by(InventoryMovement.occurred_at.desc())
    ).all()


@app.post("/api/v1/inventory/movements/{movement_id}/reverse")
def reverse_movement(
    movement_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    movement = db.get(InventoryMovement, movement_id)
    if not movement:
        raise HTTPException(status_code=404, detail="Movement not found")
    if db.scalar(select(InventoryMovement).where(InventoryMovement.reversal_of_id == movement_id)):
        raise HTTPException(status_code=409, detail="Movement already reversed")
    if movement.quantity < 0 and available_stock(db, movement.material_id) < -movement.quantity:
        raise HTTPException(status_code=409, detail="Cannot reverse because stock is insufficient")
    reversal = InventoryMovement(
        material_id=movement.material_id,
        movement_type="Reversal",
        quantity=-movement.quantity,
        unit_cost=movement.unit_cost,
        source_type="Reversal",
        source_id=movement.id,
        reference_number=movement.reference_number,
        notes=f"Reversal of {movement.id}",
        reversal_of_id=movement.id,
        created_by_id=user.id,
    )
    db.add(reversal)
    audit(db, user.id, "inventory_movement", movement.id, "reverse", {})
    db.commit()
    return {"message": "Movement reversed"}


@app.get("/api/v1/production/tasks")
def production_tasks(
    status_filter: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    stmt = select(ProductionTask)
    if status_filter:
        stmt = stmt.where(ProductionTask.status == status_filter)
    return [
        serialize_task(row)
        for row in db.scalars(stmt.order_by(ProductionTask.deadline.asc())).all()
    ]


@app.post("/api/v1/production/tasks", status_code=201)
def create_production(
    payload: ProductionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    product = db.get(Product, payload.product_id) if payload.product_id else None
    if payload.product_id and not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if not payload.product_id and not payload.product_name:
        raise HTTPException(status_code=422, detail="A product or product name is required")
    count = db.scalar(select(func.count()).select_from(ProductionTask)) or 0
    data = payload.model_dump()
    if product:
        data["product_name"] = product.name
        data["product_category"] = product.category
    task = ProductionTask(**data, task_number=f"PROD-{count + 1:04d}")
    db.add(task)
    db.flush()
    audit(db, user.id, "production_task", task.id, "create", payload.model_dump())
    db.commit()
    return serialize_task(task)


@app.patch("/api/v1/production/tasks/{task_id}")
def update_production(
    task_id: str,
    payload: ProductionUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    task = db.get(ProductionTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    product = db.get(Product, payload.product_id) if payload.product_id else None
    if payload.product_id and not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if task.version != payload.version:
        raise HTTPException(status_code=409, detail="The task changed. Refresh and retry.")
    if payload.completed_quantity > task.required_quantity:
        raise HTTPException(status_code=422, detail="Completed quantity cannot exceed required quantity")
    if payload.status == "Completed" and payload.completed_quantity < payload.required_quantity:
        raise HTTPException(status_code=422, detail="A completed task must have all units completed")
    task.task_name = payload.task_name
    task.product_id = payload.product_id
    task.product_name = product.name if product else payload.product_name
    task.product_category = product.category if product else payload.product_category
    task.required_quantity = payload.required_quantity
    task.completed_quantity = payload.completed_quantity
    task.status = payload.status
    task.priority = payload.priority
    task.start_date = payload.start_date
    task.deadline = payload.deadline
    task.notes = payload.notes
    task.version += 1
    if payload.status == "Completed":
        task.actual_completion_date = date.today()
    else:
        task.actual_completion_date = None
    audit(db, user.id, "production_task", task.id, "update", payload.model_dump())
    db.commit()
    return serialize_task(task)


@app.delete("/api/v1/production/tasks/{task_id}")
def delete_production(
    task_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    task = db.get(ProductionTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    audit(db, user.id, "production_task", task.id, "delete", {})
    db.delete(task)
    db.commit()
    return {"message": "Production task deleted"}


@app.get("/api/v1/customers")
def customers(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    return db.scalars(select(Customer).order_by(Customer.name)).all()


@app.post("/api/v1/customers", status_code=201)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    customer = Customer(**payload.model_dump())
    db.add(customer)
    db.flush()
    audit(db, user.id, "customer", customer.id, "create", payload.model_dump())
    db.commit()
    return customer


@app.post("/api/v1/orders", status_code=201)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    customer = db.get(Customer, payload.customer_id) if payload.customer_id else None
    if not customer:
        if not payload.customer_name:
            raise HTTPException(status_code=422, detail="Customer name is required")
        customer = Customer(name=payload.customer_name, phone=payload.customer_phone)
        db.add(customer)
        db.flush()
    elif payload.customer_phone:
        customer.phone = payload.customer_phone
    if not payload.items:
        raise HTTPException(status_code=422, detail="At least one product is required")
    total = Decimal("0")
    item_rows = []
    for item in payload.items:
        product = db.get(Product, item.product_id)
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
        line_total = item.unit_price * item.quantity
        total += line_total
        item_rows.append((item, product, line_total))
    count = db.scalar(select(func.count()).select_from(Order)) or 0
    order = Order(
        order_number=f"ORD-{count + 1:04d}",
        customer_id=customer.id,
        order_date=payload.order_date,
        expected_delivery_date=payload.expected_delivery_date,
        customization_requirements=payload.customization_requirements,
        total_value=total,
        advance_payment=payload.advance_payment,
        amount_paid=payload.advance_payment,
        payment_status="Fully Paid" if payload.advance_payment >= total else ("Partially Paid" if payload.advance_payment > 0 else "Unpaid"),
        order_status=payload.order_status,
        delivery_address=payload.delivery_address,
        delivery_method=payload.delivery_method,
        notes=payload.notes,
    )
    db.add(order)
    db.flush()
    for item_index, (item, product, line_total) in enumerate(item_rows, start=1):
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=line_total,
                customization=item.customization,
            )
        )
        db.add(
            ProductionTask(
                task_number=f"ORD-{count + 1:04d}-{item_index}",
                task_name=f"{product.name} order",
                product_id=product.id,
                product_name=product.name,
                product_category=product.category,
                required_quantity=item.quantity,
                completed_quantity=0,
                status="Not Started",
                priority="Medium",
                start_date=payload.order_date,
                deadline=payload.expected_delivery_date,
                order_id=order.id,
            )
        )
    if payload.advance_payment > 0:
        db.add(Payment(order_id=order.id, amount=payload.advance_payment, payment_type="Payment", payment_method="Advance"))
    if payload.expected_delivery_date:
        db.add(CalendarEvent(
            title=f"Delivery: {customer.name}",
            category="Order delivery",
            priority="High",
            event_type="Order",
            source_type="Order",
            source_id=order.id,
            related_order_id=order.id,
            starts_at=datetime.combine(payload.expected_delivery_date, datetime.min.time()),
            ends_at=datetime.combine(payload.expected_delivery_date, datetime.min.time()),
            status="Scheduled",
            notes=payload.notes,
        ))
    audit(db, user.id, "order", order.id, "create", payload.model_dump())
    db.commit()
    return serialize_order(order, db)


@app.get("/api/v1/orders")
def orders(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    rows = db.scalars(
        select(Order).where(Order.deleted_at.is_(None)).order_by(Order.order_date.desc())
    ).all()
    return [serialize_order(row, db) for row in rows]


@app.patch("/api/v1/orders/{order_id}")
def update_order(
    order_id: str,
    payload: OrderUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    order = db.get(Order, order_id)
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.version != payload.version:
        raise HTTPException(status_code=409, detail="Order changed. Refresh and retry.")
    customer = db.get(Customer, order.customer_id)
    customer.name = payload.customer_name or customer.name
    customer.phone = payload.customer_phone or customer.phone
    order.order_date = payload.order_date
    order.expected_delivery_date = payload.expected_delivery_date
    order.customization_requirements = payload.customization_requirements
    order.delivery_address = payload.delivery_address
    order.delivery_method = payload.delivery_method
    order.order_status = payload.order_status
    order.notes = payload.notes
    order.version += 1
    audit(db, user.id, "order", order.id, "update", payload.model_dump())
    db.commit()
    return serialize_order(order, db)


@app.delete("/api/v1/orders/{order_id}")
def delete_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    order = db.get(Order, order_id)
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    order.deleted_at = datetime.utcnow()
    audit(db, user.id, "order", order.id, "delete", {})
    db.commit()
    return {"message": "Order deleted"}


@app.post("/api/v1/orders/{order_id}/payments")
def add_payment(
    order_id: str,
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if payload.idempotency_key:
        existing = db.scalar(
            select(Payment).where(Payment.idempotency_key == payload.idempotency_key)
        )
        if existing:
            return serialize_order(order, db)
    signed = payload.amount if payload.payment_type == "Payment" else -payload.amount
    if payload.payment_type == "Refund" and Decimal(order.amount_paid) < payload.amount:
        raise HTTPException(status_code=409, detail="Refund exceeds amount paid")
    db.add(Payment(order_id=order.id, **payload.model_dump(exclude={"amount"}), amount=signed))
    order.amount_paid += signed
    if order.amount_paid < 0:
        raise HTTPException(status_code=409, detail="Refund exceeds paid amount")
    order.payment_status = payment_status(order)
    if payload.payment_type == "Refund" and order.amount_paid <= 0:
        order.payment_status = "Refunded"
    audit(db, user.id, "order", order.id, "payment", payload.model_dump())
    db.commit()
    return serialize_order(order, db)


@app.post("/api/v1/orders/{order_id}/deliver")
def deliver_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if db.scalar(select(Sale).where(Sale.order_id == order_id)):
        raise HTTPException(status_code=409, detail="Sale already created")
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order_id)).all()
    cost = Decimal("0")
    for item in items:
        product = db.get(Product, item.product_id)
        cost += (product.labour_cost + product.packaging_cost + product.other_direct_cost) * item.quantity
    count = db.scalar(select(func.count()).select_from(Sale)) or 0
    sale = Sale(
        sale_number=f"SALE-{count + 1:04d}",
        order_id=order.id,
        sale_date=date.today(),
        gross_amount=order.total_value,
        net_revenue=order.total_value,
        cost_of_goods_sold=cost,
        profit=order.total_value - cost,
    )
    db.add(sale)
    order.order_status = "Delivered"
    audit(db, user.id, "order", order.id, "deliver", {})
    db.commit()
    return sale


@app.get("/api/v1/sales")
def sales(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    rows = db.scalars(select(Sale).order_by(Sale.sale_date.desc())).all()
    result = []
    for sale in rows:
        order = db.get(Order, sale.order_id) if sale.order_id else None
        result.append({
            column.name: serial(getattr(sale, column.name))
            for column in sale.__table__.columns
        } | {
            "order_number": order.order_number if order else "",
            "customer_name": db.get(Customer, order.customer_id).name if order and db.get(Customer, order.customer_id) else "",
            "items": [
                {
                    "product_name": db.get(Product, item.product_id).name if db.get(Product, item.product_id) else "",
                    "quantity": item.quantity,
                    "line_total": float(item.line_total),
                }
                for item in db.scalars(select(OrderItem).where(OrderItem.order_id == sale.order_id)).all()
            ] if order else [],
        })
    return result


@app.get("/api/v1/sales/summary")
def sales_summary(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    sales_rows = db.scalars(select(Sale)).all()
    payment_total = db.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.amount > 0)
    ) or 0
    outstanding = db.scalar(
        select(func.coalesce(func.sum(Order.total_value - Order.amount_paid), 0)).where(
            Order.deleted_at.is_(None), Order.order_status != "Cancelled"
        )
    ) or 0
    return {
        "total_sales": float(sum((Decimal(row.gross_amount) for row in sales_rows), Decimal("0"))),
        "total_revenue": float(sum((Decimal(row.net_revenue) for row in sales_rows), Decimal("0"))),
        "money_received": float(payment_total),
        "outstanding": float(outstanding),
    }


@app.post("/api/v1/expenses", status_code=201)
def create_expense(
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    count = db.scalar(select(func.count()).select_from(Expense)) or 0
    expense = Expense(**payload.model_dump(), expense_number=f"EXP-{count + 1:04d}")
    db.add(expense)
    db.flush()
    audit(db, user.id, "expense", expense.id, "create", payload.model_dump())
    db.commit()
    return expense


@app.get("/api/v1/expenses")
def expenses(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    return db.scalars(select(Expense).where(Expense.deleted_at.is_(None)).order_by(Expense.expense_date.desc())).all()


@app.post("/api/v1/investments", status_code=201)
def create_investment(
    payload: InvestmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    count = db.scalar(select(func.count()).select_from(Investment)) or 0
    investment = Investment(**payload.model_dump(), investment_number=f"INV-{count + 1:04d}")
    db.add(investment)
    db.flush()
    audit(db, user.id, "investment", investment.id, "create", payload.model_dump())
    db.commit()
    return investment


@app.get("/api/v1/investments")
def investments(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    return db.scalars(select(Investment).order_by(Investment.investment_date.desc())).all()


@app.post("/api/v1/purchases", status_code=201)
def create_purchase(
    payload: PurchaseCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if not payload.items:
        raise HTTPException(status_code=422, detail="At least one material is required")
    total = Decimal("0")
    rows = []
    for item in payload.items:
        material = resolve_material(db, item)
        line_total = item.quantity * item.unit_cost
        total += line_total
        rows.append((material, item, line_total))
    count = db.scalar(select(func.count()).select_from(Purchase)) or 0
    purchase = Purchase(
        purchase_number=f"PUR-{count + 1:04d}",
        supplier=payload.supplier,
        purchase_date=payload.purchase_date,
        total_amount=total,
        payment_method=payload.payment_method,
        receipt_path=payload.receipt_path,
        notes=payload.notes,
    )
    db.add(purchase)
    db.flush()
    for material, item, line_total in rows:
        db.add(PurchaseItem(
            purchase_id=purchase.id,
            material_id=material.id,
            quantity=item.quantity,
            unit_cost=item.unit_cost,
            line_total=line_total,
        ))
        add_movement(
            db,
            material.id,
            item.quantity,
            "Purchase",
            "Purchase",
            purchase.id,
            item.unit_cost,
            purchase.purchase_number,
            payload.notes,
            user.id,
        )
    audit(db, user.id, "purchase", purchase.id, "create", payload.model_dump())
    db.commit()
    return purchase_payload(purchase, db)


@app.get("/api/v1/purchases")
def purchases(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    rows = db.scalars(
        select(Purchase)
        .where(Purchase.deleted_at.is_(None))
        .order_by(Purchase.purchase_date.desc())
    ).all()
    return [purchase_payload(row, db) for row in rows]


@app.patch("/api/v1/purchases/{purchase_id}")
def update_purchase(
    purchase_id: str,
    payload: PurchaseUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    purchase = db.get(Purchase, purchase_id)
    if not purchase or purchase.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    if not payload.items:
        raise HTTPException(status_code=422, detail="At least one material is required")

    reverse_purchase_movements(db, purchase.id, user.id)
    total = Decimal("0")
    rows = []
    for item in payload.items:
        material = resolve_material(db, item)
        line_total = item.quantity * item.unit_cost
        total += line_total
        rows.append((material, item, line_total))

    purchase.supplier = payload.supplier
    purchase.purchase_date = payload.purchase_date
    purchase.total_amount = total
    purchase.payment_method = payload.payment_method
    purchase.receipt_path = payload.receipt_path
    purchase.notes = payload.notes

    existing_items = db.scalars(
        select(PurchaseItem).where(PurchaseItem.purchase_id == purchase.id)
    ).all()
    for item in existing_items:
        db.delete(item)
    db.flush()

    for material, item, line_total in rows:
        db.add(PurchaseItem(
            purchase_id=purchase.id,
            material_id=material.id,
            quantity=item.quantity,
            unit_cost=item.unit_cost,
            line_total=line_total,
        ))
        add_movement(
            db,
            material.id,
            item.quantity,
            "Purchase",
            "Purchase",
            purchase.id,
            item.unit_cost,
            purchase.purchase_number,
            payload.notes,
            user.id,
        )
    audit(db, user.id, "purchase", purchase.id, "update", payload.model_dump())
    db.commit()
    return purchase_payload(purchase, db)


@app.delete("/api/v1/purchases/{purchase_id}")
def delete_purchase(
    purchase_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    purchase = db.get(Purchase, purchase_id)
    if not purchase or purchase.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    reverse_purchase_movements(db, purchase.id, user.id)
    purchase.deleted_at = datetime.utcnow()
    audit(db, user.id, "purchase", purchase.id, "delete", {})
    db.commit()
    return {"message": "Purchase deleted"}


@app.post("/api/v1/purchases/{purchase_id}/receipt")
async def upload_purchase_receipt(
    purchase_id: str,
    receipt: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    purchase = db.get(Purchase, purchase_id)
    if not purchase or purchase.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    allowed_types = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
    if receipt.content_type not in allowed_types:
        raise HTTPException(status_code=422, detail="Receipt must be a JPG, PNG, WEBP, or PDF")
    content = await receipt.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Receipt exceeds 5 MB")
    upload_dir = Path("uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(receipt.filename or "").suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".pdf"}:
        raise HTTPException(status_code=422, detail="Unsupported receipt file extension")
    filename = f"{uuid4().hex}{suffix}"
    path = upload_dir / filename
    path.write_bytes(content)
    purchase.receipt_path = str(path)
    audit(db, user.id, "purchase", purchase.id, "receipt-upload", {"receipt_path": str(path)})
    db.commit()
    return {"receipt_path": str(path)}


@app.get("/api/v1/equipment")
def equipment(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    return db.scalars(select(Equipment).order_by(Equipment.name)).all()


@app.post("/api/v1/cost-calculator")
def cost_calculator(payload: CostRequest):
    total_cost = payload.material_cost + payload.labour_cost + payload.packaging_cost + payload.other_direct_cost
    profit = payload.selling_price - total_cost
    margin = (profit / payload.selling_price * 100) if payload.selling_price > 0 else Decimal("0")
    suggested = total_cost / (1 - payload.target_margin / 100)
    return {
        "total_production_cost": total_cost,
        "profit_per_unit": profit,
        "profit_margin": margin,
        "suggested_selling_price": suggested,
        "bulk_production_cost": total_cost * payload.quantity,
        "bulk_suggested_selling_price": suggested * payload.quantity,
    }


@app.get("/api/v1/dashboard/summary")
def dashboard(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    total_investment = db.scalar(select(func.coalesce(func.sum(Investment.amount), 0))) or 0
    expense_total = db.scalar(select(func.coalesce(func.sum(Expense.amount), 0)).where(Expense.deleted_at.is_(None))) or 0
    purchase_total = db.scalar(select(func.coalesce(func.sum(Purchase.total_amount), 0)).where(Purchase.deleted_at.is_(None))) or 0
    total_expenses = Decimal(expense_total) + Decimal(purchase_total)
    total_sales = db.scalar(select(func.coalesce(func.sum(Sale.gross_amount), 0))) or 0
    total_revenue = db.scalar(select(func.coalesce(func.sum(Sale.net_revenue), 0))) or 0
    total_profit = db.scalar(select(func.coalesce(func.sum(Sale.profit), 0))) or 0
    outstanding = db.scalar(select(func.coalesce(func.sum(Order.total_value - Order.amount_paid), 0)).where(Order.order_status != "Cancelled")) or 0
    cash_received = db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.amount > 0)) or 0
    available_cash = Decimal(total_investment) + Decimal(cash_received) - Decimal(total_expenses)
    today = date.today()
    tasks = db.scalars(select(ProductionTask)).all()
    overdue = sum(1 for task in tasks if task.deadline and task.deadline < today and task.completed_quantity < task.required_quantity)
    upcoming = [
        {
            "id": task.id,
            "title": task.task_number,
            "deadline": task.deadline,
            "status": task.status,
        }
        for task in tasks
        if task.deadline and today <= task.deadline <= today + timedelta(days=7)
    ]
    materials = db.scalars(select(Material).where(Material.is_active.is_(True))).all()
    low_stock = []
    for material in materials:
        stock = available_stock(db, material.id)
        if stock <= material.minimum_stock_level:
            low_stock.append({"id": material.id, "name": material.name, "available": stock, "minimum": material.minimum_stock_level})
    return {
        "financial": {
            "total_investment": Decimal(total_investment),
            "total_expenses": Decimal(total_expenses),
            "total_sales": Decimal(total_sales),
            "total_revenue": Decimal(total_revenue),
            "total_profit": Decimal(total_profit),
            "outstanding_customer_payments": Decimal(outstanding),
            "available_cash": available_cash,
        },
        "production": {
            "total_products": db.scalar(select(func.count()).select_from(Product).where(Product.deleted_at.is_(None))) or 0,
            "completed_products": db.scalar(select(func.count()).select_from(Product).where(Product.status == "Completed", Product.deleted_at.is_(None))) or 0,
            "in_progress": sum(1 for task in tasks if task.status == "In Progress"),
            "pending": sum(1 for task in tasks if task.status in ("Not Started", "Pending", "Waiting for Materials")),
            "overdue": overdue,
            "upcoming_deadlines": upcoming,
        },
        "inventory": {
            "total_materials": len(materials),
            "available_stock": sum((available_stock(db, item.id) for item in materials), Decimal("0")),
            "low_stock_count": len(low_stock),
            "low_stock": low_stock,
        },
        "recent_activity": db.scalars(select(AuditLog).order_by(AuditLog.occurred_at.desc()).limit(10)).all(),
    }


@app.get("/api/v1/dashboard/monthly")
def monthly_dashboard(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    rows = []
    for offset in range(5, -1, -1):
        month = date.today().replace(day=1) - timedelta(days=offset * 31)
        month = month.replace(day=1)
        start = month
        end = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
        revenue = db.scalar(select(func.coalesce(func.sum(Sale.net_revenue), 0)).where(Sale.sale_date >= start, Sale.sale_date < end)) or 0
        expense_total = db.scalar(select(func.coalesce(func.sum(Expense.amount), 0)).where(Expense.expense_date >= start, Expense.expense_date < end, Expense.deleted_at.is_(None))) or 0
        purchase_total = db.scalar(select(func.coalesce(func.sum(Purchase.total_amount), 0)).where(Purchase.purchase_date >= start, Purchase.purchase_date < end, Purchase.deleted_at.is_(None))) or 0
        expenses = Decimal(expense_total) + Decimal(purchase_total)
        rows.append({"month": month.strftime("%b"), "revenue": float(revenue), "expenses": float(expenses), "profit": float(revenue - expenses)})
    return rows


@app.get("/api/v1/analytics/summary")
def analytics_summary(
    period: str = "Current Month",
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if period == "Previous Month":
        first = today.replace(day=1)
        end_date = first - timedelta(days=1)
        start_date = end_date.replace(day=1)
    elif period == "Last 3 Months":
        start_date = (today.replace(day=1) - timedelta(days=62)).replace(day=1)
        end_date = today
    elif period == "Last 6 Months":
        start_date = (today.replace(day=1) - timedelta(days=153)).replace(day=1)
        end_date = today
    elif period == "Current Year":
        start_date = today.replace(month=1, day=1)
        end_date = today
    elif period == "All Time":
        start_date = date(2000, 1, 1)
        end_date = today
    elif period == "Custom Date Range" and start and end:
        start_date, end_date = start, end
    else:
        start_date = today.replace(day=1)
        end_date = today

    revenue = db.scalar(
        select(func.coalesce(func.sum(Sale.net_revenue), 0)).where(
            Sale.sale_date >= start_date, Sale.sale_date <= end_date
        )
    ) or 0
    manual_expenses = db.scalar(
        select(func.coalesce(func.sum(Expense.amount), 0)).where(
            Expense.deleted_at.is_(None), Expense.expense_date >= start_date,
            Expense.expense_date <= end_date
        )
    ) or 0
    purchase_expenses = db.scalar(
        select(func.coalesce(func.sum(Purchase.total_amount), 0)).where(
            Purchase.deleted_at.is_(None), Purchase.purchase_date >= start_date,
            Purchase.purchase_date <= end_date
        )
    ) or 0
    expenses = Decimal(manual_expenses) + Decimal(purchase_expenses)
    investment = db.scalar(
        select(func.coalesce(func.sum(Investment.amount), 0)).where(
            Investment.investment_date >= start_date,
            Investment.investment_date <= end_date,
        )
    ) or 0
    payments_received = db.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.amount > 0,
            Payment.paid_at >= datetime.combine(start_date, datetime.min.time()),
            Payment.paid_at <= datetime.combine(end_date, datetime.max.time()),
        )
    ) or 0
    outstanding = db.scalar(
        select(func.coalesce(func.sum(Order.total_value - Order.amount_paid), 0)).where(
            Order.deleted_at.is_(None), Order.order_status != "Cancelled"
        )
    ) or 0
    orders_received = db.scalar(
        select(func.count()).select_from(Order).where(
            Order.deleted_at.is_(None), Order.order_date >= start_date,
            Order.order_date <= end_date
        )
    ) or 0
    product_sales = db.scalar(
        select(func.coalesce(func.sum(OrderItem.quantity), 0)).join(Order).where(
            Order.deleted_at.is_(None), Order.order_date >= start_date,
            Order.order_date <= end_date
        )
    ) or 0
    tasks = db.scalars(select(ProductionTask)).all()
    completed_units = sum(task.completed_quantity for task in tasks)
    required_units = sum(task.required_quantity for task in tasks)
    production_progress = (
        Decimal(completed_units) / Decimal(required_units) * Decimal("100")
        if required_units else Decimal("0")
    )
    revenue_trend = []
    expense_trend = []
    profit_trend = []
    cursor = start_date.replace(day=1)
    while cursor <= end_date:
        next_month = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_revenue = db.scalar(
            select(func.coalesce(func.sum(Sale.net_revenue), 0)).where(
                Sale.sale_date >= cursor, Sale.sale_date < next_month
            )
        ) or 0
        month_expenses = db.scalar(
            select(func.coalesce(func.sum(Expense.amount), 0)).where(
                Expense.deleted_at.is_(None), Expense.expense_date >= cursor,
                Expense.expense_date < next_month
            )
        ) or 0
        month_purchases = db.scalar(
            select(func.coalesce(func.sum(Purchase.total_amount), 0)).where(
                Purchase.deleted_at.is_(None), Purchase.purchase_date >= cursor,
                Purchase.purchase_date < next_month
            )
        ) or 0
        month_expense = Decimal(month_expenses) + Decimal(month_purchases)
        label = cursor.strftime("%b %Y")
        revenue_trend.append({"period": label, "value": float(month_revenue)})
        expense_trend.append({"period": label, "value": float(month_expense)})
        profit_trend.append({"period": label, "value": float(Decimal(month_revenue) - month_expense)})
        cursor = next_month

    product_sales_map = {}
    order_items = db.scalars(
        select(OrderItem).join(Order).where(
            Order.deleted_at.is_(None), Order.order_date >= start_date,
            Order.order_date <= end_date
        )
    ).all()
    for item in order_items:
        product = db.get(Product, item.product_id)
        name = product.name if product else "Unknown"
        product_sales_map[name] = product_sales_map.get(name, 0) + item.quantity

    expense_category_map = {}
    expense_rows = db.scalars(
        select(Expense).where(
            Expense.deleted_at.is_(None), Expense.expense_date >= start_date,
            Expense.expense_date <= end_date
        )
    ).all()
    for expense in expense_rows:
        expense_category_map[expense.category] = expense_category_map.get(expense.category, Decimal("0")) + Decimal(expense.amount)

    order_status_map = {}
    order_rows = db.scalars(
        select(Order).where(
            Order.deleted_at.is_(None), Order.order_date >= start_date,
            Order.order_date <= end_date
        )
    ).all()
    for order in order_rows:
        order_status_map[order.order_status] = order_status_map.get(order.order_status, 0) + 1

    production_status_map = {}
    for task in tasks:
        production_status_map[task.status] = production_status_map.get(task.status, 0) + 1
    return {
        "period": period,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "metrics": {
            "revenue": float(revenue),
            "expenses": float(expenses),
            "net_profit": float(Decimal(revenue) - expenses),
            "investment": float(investment),
            "customer_payments_received": float(payments_received),
            "outstanding_balances": float(outstanding),
            "orders_received": orders_received,
            "products_sold": int(product_sales),
            "production_progress": float(production_progress),
        },
        "revenue_trend": revenue_trend,
        "expense_trend": expense_trend,
        "profit_trend": profit_trend,
        "product_sales": [{"name": k, "value": v} for k, v in product_sales_map.items()],
        "expense_categories": [{"name": k, "value": float(v)} for k, v in expense_category_map.items()],
        "order_statuses": [{"name": k, "value": v} for k, v in order_status_map.items()],
        "production_progress_chart": [{"name": k, "value": v} for k, v in production_status_map.items()],
    }


@app.get("/api/v1/calendar/events")
def calendar_events(
    start: date | None = None,
    end: date | None = None,
    view: str = "Upcoming",
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if view == "Monthly":
        start = today.replace(day=1)
        end = (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    elif view == "Weekly":
        start = today
        end = today + timedelta(days=6)
    elif view == "Daily" or view == "Today":
        start = today
        end = today
    elif view == "Tomorrow":
        start = today + timedelta(days=1)
        end = start
    elif view == "Overdue":
        start = date(2000, 1, 1)
        end = today
    elif view == "Completed":
        start = start or date(2000, 1, 1)
        end = end or today
    else:
        start = start or today
        end = end or today + timedelta(days=31)
    stmt = select(CalendarEvent).where(
        CalendarEvent.deleted_at.is_(None),
        CalendarEvent.starts_at >= datetime.combine(start, datetime.min.time()),
        CalendarEvent.starts_at <= datetime.combine(end, datetime.max.time()),
    )
    if view == "Overdue":
        stmt = stmt.where(CalendarEvent.status != "Completed", CalendarEvent.ends_at < datetime.combine(today, datetime.min.time()))
    elif view == "Completed":
        stmt = stmt.where(CalendarEvent.status == "Completed")
    rows = db.scalars(stmt.order_by(CalendarEvent.starts_at)).all()
    return [serialize_calendar_event(row) for row in rows]


@app.post("/api/v1/calendar/events", status_code=201)
def create_calendar_event(
    payload: CalendarEventCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    event = CalendarEvent(
        title=payload.title,
        category=payload.category,
        priority=payload.priority,
        event_type=payload.category,
        source_type="Manual",
        source_id=str(uuid4()),
        related_product_id=payload.related_product_id,
        related_order_id=payload.related_order_id,
        starts_at=datetime.combine(payload.start_date, datetime.min.time()),
        ends_at=datetime.combine(payload.deadline or payload.start_date, datetime.min.time()),
        status=payload.status,
        notes=payload.description,
    )
    db.add(event)
    db.flush()
    audit(db, user.id, "calendar_event", event.id, "create", payload.model_dump())
    db.commit()
    return serialize_calendar_event(event)


@app.patch("/api/v1/calendar/events/{event_id}")
def update_calendar_event(
    event_id: str,
    payload: CalendarEventUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    event = db.get(CalendarEvent, event_id)
    if not event or event.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Event not found")
    if event.version != payload.version:
        raise HTTPException(status_code=409, detail="Event changed. Refresh and retry.")
    event.title = payload.title
    event.category = payload.category
    event.priority = payload.priority
    event.event_type = payload.category
    event.related_product_id = payload.related_product_id
    event.related_order_id = payload.related_order_id
    event.starts_at = datetime.combine(payload.start_date, datetime.min.time())
    event.ends_at = datetime.combine(payload.deadline or payload.start_date, datetime.min.time())
    event.status = payload.status
    event.notes = payload.description
    event.version += 1
    if payload.status == "Completed":
        event.completed_at = datetime.utcnow()
    audit(db, user.id, "calendar_event", event.id, "update", payload.model_dump())
    db.commit()
    return serialize_calendar_event(event)


@app.delete("/api/v1/calendar/events/{event_id}")
def delete_calendar_event(
    event_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    event = db.get(CalendarEvent, event_id)
    if not event or event.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Event not found")
    event.deleted_at = datetime.utcnow()
    audit(db, user.id, "calendar_event", event.id, "delete", {})
    db.commit()
    return {"message": "Event deleted"}


@app.get("/api/v1/exports/csv")
def export_csv(
    entity: str,
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    mapping = {"products": Product, "materials": Material, "production": ProductionTask, "expenses": Expense, "orders": Order, "sales": Sale}
    model = mapping.get(entity)
    if not model:
        raise HTTPException(status_code=400, detail="Unknown export entity")
    rows = db.scalars(select(model)).all()
    output = io.StringIO()
    writer = csv.writer(output)
    columns = [column.name for column in model.__table__.columns]
    writer.writerow(columns)
    for row in rows:
        writer.writerow([serial(getattr(row, column)) for column in columns])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{entity}.csv"'},
    )


@app.get("/api/v1/exports/xlsx")
def export_xlsx(
    entity: str,
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    mapping = {"products": Product, "materials": Material, "production": ProductionTask, "expenses": Expense, "orders": Order, "sales": Sale}
    model = mapping.get(entity)
    if not model:
        raise HTTPException(status_code=400, detail="Unknown export entity")
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = entity
    columns = [column.name for column in model.__table__.columns]
    sheet.append(columns)
    for row in db.scalars(select(model)).all():
        sheet.append([serial(getattr(row, column)) for column in columns])
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{entity}.xlsx"'},
    )


@app.post("/api/v1/backups")
def backup(db: Session = Depends(get_db), _user: User = Depends(current_user)):
    create_daily_backup()
    path = settings.backup_path / f"bloomcraft-{date.today().isoformat()}.db"
    return {"path": str(path), "created_at": datetime.utcnow()}


@app.post("/api/v1/database/reset")
def reset_database(
    confirmation: str = Query(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if confirmation != "RESET BLOOMCRAFT":
        raise HTTPException(status_code=400, detail="Typed confirmation required")
    create_daily_backup()
    db.close()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    fresh = next(get_db())
    try:
        owner = User(email="bhoomika@brundu7", password_hash=hash_password("chaibhoomipadma098!"), display_name="BloomCraft Owner")
        fresh.add(owner)
        fresh.flush()
        seed_products(fresh)
        fresh.commit()
    finally:
        fresh.close()
    return {"message": "Database reset complete"}

