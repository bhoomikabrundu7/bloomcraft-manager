import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_bloomcraft.db"
os.environ["BACKUP_DIR"] = "./test_backups"

from fastapi.testclient import TestClient

from app.db import engine
from app.main import app


def login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "bhoomika@brundu7", "password": "chaibhoomipadma098!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_seed_and_dashboard():
    with TestClient(app) as client:
        headers = login(client)
        products = client.get("/api/v1/products", headers=headers)
        tasks = client.get("/api/v1/production/tasks", headers=headers)
        dashboard = client.get("/api/v1/dashboard/summary", headers=headers)

        assert products.status_code == 200
        assert len(products.json()) == 12
        assert len([row for row in products.json() if row["status"] == "Completed"]) == 12
        assert len(tasks.json()) == 2
        assert {row["required_quantity"] for row in tasks.json()} == {1, 5}
        assert all(row["deadline"] is None for row in tasks.json())
        assert dashboard.json()["financial"]["total_investment"] == 0
        assert dashboard.json()["inventory"]["total_materials"] == 0


def test_health_and_cors():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        cors = client.options(
            "/health",
            headers={
                "Origin": "https://example.vercel.app",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert cors.status_code == 200
        assert cors.headers["access-control-allow-origin"] == "https://example.vercel.app"


def test_cost_and_stock_rules():
    with TestClient(app) as client:
        headers = login(client)
        result = client.post(
            "/api/v1/cost-calculator",
            json={
                "material_cost": 10,
                "labour_cost": 5,
                "packaging_cost": 2,
                "other_direct_cost": 3,
                "selling_price": 40,
                "target_margin": 40,
                "quantity": 3,
            },
        )
        assert result.status_code == 200
        assert result.json()["total_production_cost"] == 20
        assert result.json()["profit_per_unit"] == 20

        material = client.post(
            "/api/v1/materials",
            headers=headers,
            json={"name": "Test glue", "unit": "ml", "opening_stock": 10, "minimum_stock_level": 2},
        )
        assert material.status_code == 201
        material_id = material.json()["id"]
        stock_out = client.post(
            f"/api/v1/materials/{material_id}/stock-out",
            headers=headers,
            json={"quantity": 20},
        )
        assert stock_out.status_code == 409


def test_product_production_purchase_workflows():
    with TestClient(app) as client:
        headers = login(client)
        products = client.get("/api/v1/products", headers=headers).json()
        product = next(row for row in products if row["name"] == "Daisy bouquet")

        changed = client.patch(
            f"/api/v1/products/{product['id']}",
            headers=headers,
            json={
                "name": product["name"],
                "category": product["category"],
                "status": "Available for Sale",
                "selling_price": 450,
                "material_cost": 60,
                "labour_cost": 100,
                "packaging_cost": 50,
                "other_direct_cost": 100,
                "version": product["version"],
            },
        )
        assert changed.status_code == 200
        assert changed.json()["selling_price"] == 450
        assert changed.json()["expected_profit"] == 140
        assert changed.json()["profit_margin"] == 31.11111111111111

        task = client.post(
            "/api/v1/production/tasks",
            headers=headers,
            json={
                "task_name": "Test task",
                "product_id": product["id"],
                "required_quantity": 3,
                "completed_quantity": 0,
                "status": "Not Started",
                "priority": "Medium",
            },
        )
        assert task.status_code == 201
        completed = client.patch(
            f"/api/v1/production/tasks/{task.json()['id']}",
            headers=headers,
            json={
                "task_name": "Test task",
                "product_id": product["id"],
                "product_name": product["name"],
                "product_category": product["category"],
                "required_quantity": 3,
                "completed_quantity": 3,
                "status": "Completed",
                "priority": "Medium",
                "start_date": None,
                "deadline": None,
                "notes": None,
                "version": task.json()["version"],
            },
        )
        assert completed.status_code == 200
        assert completed.json()["remaining_quantity"] == 0
        assert completed.json()["progress_percentage"] == 100
        assert client.delete(
            f"/api/v1/production/tasks/{task.json()['id']}",
            headers=headers,
        ).status_code == 200

        purchase = client.post(
            "/api/v1/purchases",
            headers=headers,
            json={
                "supplier": "Test Supplier",
                "purchase_date": "2026-12-23",
                "payment_method": "Cash",
                "items": [{
                    "material_name": "Test pipe cleaners",
                    "category": "Consumable",
                    "unit": "metres",
                    "quantity": 100,
                    "unit_cost": 5,
                }],
            },
        )
        assert purchase.status_code == 201
        assert purchase.json()["total_amount"] == 500
        material = next(
            row for row in client.get("/api/v1/materials", headers=headers).json()
            if row["name"] == "Test pipe cleaners"
        )
        assert material["available_stock"] == 100
        assert client.get("/api/v1/dashboard/summary", headers=headers).json()["financial"]["total_expenses"] == 500

        edited = client.patch(
            f"/api/v1/purchases/{purchase.json()['id']}",
            headers=headers,
            json={
                "supplier": "Test Supplier",
                "purchase_date": "2026-12-23",
                "payment_method": "Cash",
                "receipt_path": None,
                "notes": None,
                "items": [{
                    "material_id": material["id"],
                    "material_name": "Test pipe cleaners",
                    "category": "Consumable",
                    "unit": "metres",
                    "quantity": 50,
                    "unit_cost": 5,
                }],
            },
        )
        assert edited.status_code == 200
        edited_material = next(
            row for row in client.get("/api/v1/materials", headers=headers).json()
            if row["name"] == "Test pipe cleaners"
        )
        assert edited_material["available_stock"] == 50
        assert client.delete(
            f"/api/v1/purchases/{purchase.json()['id']}",
            headers=headers,
        ).status_code == 200
        deleted_material = next(
            row for row in client.get("/api/v1/materials", headers=headers).json()
            if row["name"] == "Test pipe cleaners"
        )
        assert deleted_material["available_stock"] == 0


def test_order_sales_calendar_and_analytics_workflows():
    with TestClient(app) as client:
        headers = login(client)
        product = client.get("/api/v1/products", headers=headers).json()[0]
        order = client.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "customer_name": "Test Customer",
                "customer_phone": "9999999999",
                "order_date": "2026-12-23",
                "expected_delivery_date": "2026-12-30",
                "delivery_address": "Test address",
                "delivery_method": "Pickup",
                "advance_payment": 100,
                "order_status": "Confirmed",
                "items": [{
                    "product_id": product["id"],
                    "quantity": 2,
                    "unit_price": 250,
                    "customization": "Test",
                }],
            },
        )
        assert order.status_code == 201
        assert order.json()["total_value"] == 500
        assert order.json()["outstanding_balance"] == 400

        payment = client.post(
            f"/api/v1/orders/{order.json()['id']}/payments",
            headers=headers,
            json={
                "amount": 400,
                "payment_type": "Payment",
                "payment_method": "UPI",
                "idempotency_key": "test-order-payment",
            },
        )
        assert payment.status_code == 200
        assert payment.json()["amount_paid"] == 500
        assert payment.json()["payment_status"] == "Fully Paid"
        assert payment.json()["outstanding_balance"] == 0

        sale = client.post(
            f"/api/v1/orders/{order.json()['id']}/deliver",
            headers=headers,
        )
        assert sale.status_code == 200
        assert sale.json()["net_revenue"] == 500

        event = client.post(
            "/api/v1/calendar/events",
            headers=headers,
            json={
                "title": "Test reminder",
                "category": "Business reminder",
                "priority": "High",
                "start_date": "2026-12-23",
                "deadline": "2026-12-23",
                "status": "Scheduled",
            },
        )
        assert event.status_code == 201

        analytics = client.get(
            "/api/v1/analytics/summary?period=Current%20Month",
            headers=headers,
        )
        assert analytics.status_code == 200
        assert analytics.json()["metrics"]["orders_received"] == 1
        assert analytics.json()["metrics"]["revenue"] == 500

        photo = client.post(
            f"/api/v1/products/{product['id']}/image",
            headers=headers,
            files={"photo": ("test.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        )
        assert photo.status_code == 200
        assert photo.json()["image_path"].startswith("/uploads/products/")
        Path(photo.json()["image_path"].lstrip("/")).unlink(missing_ok=True)


def test_cleanup():
    engine.dispose()
    Path("test_bloomcraft.db").unlink(missing_ok=True)
    Path("test_bloomcraft.db-shm").unlink(missing_ok=True)
    Path("test_bloomcraft.db-wal").unlink(missing_ok=True)
