import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
os.environ.setdefault("JWT_SECRET", "asset-route-test-secret-longer-than-thirty-two")

from app.auth_context import AuthContext
from app.database import (
    Base,
    CatalogProduct,
    Company,
    Employee,
    InventoryAdjustment,
    InventoryItem,
    Location,
)
from app.main import app
from app.web_sessions import create_employee_session, get_web_db


class AssetRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        with self.Session() as db:
            db.add(Company(id="co", name="Company", code="ASSET", password_hash="x"))
            db.flush()
            db.add_all(
                [
                    Location(
                        id="l1",
                        company_id="co",
                        name="Sayville",
                        store_number="5127",
                        timezone="America/New_York",
                    ),
                    Location(
                        id="l2",
                        company_id="co",
                        name="Selden",
                        store_number="5345",
                        timezone="America/New_York",
                    ),
                    Employee(
                        id="e",
                        company_id="co",
                        name="Employee",
                        pin_hash="x",
                        role="employee",
                        location_ids=["l1"],
                        auth_version=1,
                    ),
                    Employee(
                        id="s",
                        company_id="co",
                        name="Supervisor",
                        pin_hash="x",
                        role="supervisor",
                        location_ids=["l1"],
                        auth_version=1,
                    ),
                    Employee(
                        id="a",
                        company_id="co",
                        name="Admin",
                        pin_hash="x",
                        role="admin",
                        location_ids=[],
                        auth_version=1,
                    ),
                ]
            )
            db.commit()

        def db_dependency():
            with self.Session() as db:
                yield db

        app.dependency_overrides[get_web_db] = db_dependency
        self.client = TestClient(app, base_url="https://testserver")
        self.login("s", "supervisor", "l1")

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.close()
        self.engine.dispose()

    def login(self, employee_id, role, location_id):
        token, csrf = create_employee_session(
            AuthContext("co", employee_id, role, location_id, 1)
        )
        self.client.cookies.set("pom_session", token)
        self.headers = {"X-CSRF-Token": csrf}

    def inventory_body(self, **changes):
        base = {
            "location_id": "l1",
            "name": "24 lb paper",
            "sku": "PAPER-24",
            "category": "Paper",
            "unit": "ream",
            "quantity": 10,
            "reorder_point": 3,
            "target_stock": 12,
            "cost_per_unit": 6.5,
            "vendor": "Paper Vendor",
            "vendor_sku": "PV-24",
            "notes": "",
            "active": True,
        }
        return base | changes

    def equipment_body(self, **changes):
        base = {
            "location_id": "l1",
            "name": "Wide Format Printer",
            "category": "Printer",
            "asset_tag": "WF-1",
            "manufacturer": "Example",
            "model": "Pro 9000",
            "serial_number": "SN123",
            "status": "Operational",
            "purchase_date": None,
            "warranty_expiration": None,
            "vendor": "Equipment Vendor",
            "service_provider": "Service Co",
            "next_service_date": (datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=1)).isoformat(),
            "notes": "",
            "active": True,
        }
        return base | changes

    def test_inventory_adjustment_history_summary_and_conflict(self):
        created = self.client.post(
            "/api/inventory",
            json=self.inventory_body(),
            headers=self.headers,
        )
        self.assertEqual(created.status_code, 201, created.text)
        item = created.json()
        self.assertEqual(item["quantity"], 10)
        self.assertFalse(item["low_stock"])

        opening = self.client.get(f"/api/inventory/{item['id']}/history").json()["adjustments"]
        self.assertEqual(len(opening), 1)
        self.assertEqual(opening[0]["change_amount"], 10)
        self.assertEqual(opening[0]["resulting_quantity"], 10)
        self.assertEqual(opening[0]["adjusted_by_name"], "Supervisor")

        self.login("e", "employee", "l1")
        adjusted = self.client.post(
            f"/api/inventory/{item['id']}/adjust",
            json={
                "version": item["version"],
                "mode": "remove",
                "quantity": 8,
                "reason": "Used",
                "notes": "Production use",
            },
            headers=self.headers,
        )
        self.assertEqual(adjusted.status_code, 200, adjusted.text)
        adjusted_item = adjusted.json()
        self.assertEqual(adjusted_item["quantity"], 2)
        self.assertTrue(adjusted_item["low_stock"])

        stale = self.client.post(
            f"/api/inventory/{item['id']}/adjust",
            json={
                "version": item["version"],
                "mode": "remove",
                "quantity": 1,
                "reason": "Used",
                "notes": "",
            },
            headers=self.headers,
        )
        self.assertEqual(stale.status_code, 409)

        too_low = self.client.post(
            f"/api/inventory/{item['id']}/adjust",
            json={
                "version": adjusted_item["version"],
                "mode": "remove",
                "quantity": 50,
                "reason": "Used",
                "notes": "",
            },
            headers=self.headers,
        )
        self.assertEqual(too_low.status_code, 400)

        history = self.client.get(f"/api/inventory/{item['id']}/history")
        self.assertEqual(history.status_code, 200, history.text)
        self.assertEqual(len(history.json()["adjustments"]), 2)
        self.assertEqual(history.json()["adjustments"][0]["adjusted_by_name"], "Employee")

        summary = self.client.get("/api/inventory/summary").json()
        self.assertEqual(summary["active_items"], 1)
        self.assertEqual(summary["low_stock"], 1)
        self.assertEqual(summary["out_of_stock"], 0)

    def test_inventory_zero_quantity_has_no_opening_adjustment(self):
        created = self.client.post(
            "/api/inventory", json=self.inventory_body(quantity=0), headers=self.headers
        )
        self.assertEqual(created.status_code, 201, created.text)
        history = self.client.get(f"/api/inventory/{created.json()['id']}/history")
        self.assertEqual(history.status_code, 200, history.text)
        self.assertEqual(history.json()["adjustments"], [])

    def test_inventory_management_permissions(self):
        self.login("e", "employee", "l1")
        denied = self.client.post(
            "/api/inventory",
            json=self.inventory_body(),
            headers=self.headers,
        )
        self.assertEqual(denied.status_code, 403)

        self.login("s", "supervisor", "l1")
        wrong_store = self.client.post(
            "/api/inventory",
            json=self.inventory_body(location_id="l2"),
            headers=self.headers,
        )
        self.assertEqual(wrong_store.status_code, 403)

        self.login("a", "admin", "l1")
        allowed = self.client.post(
            "/api/inventory",
            json=self.inventory_body(location_id="l2", name="Selden toner"),
            headers=self.headers,
        )
        self.assertEqual(allowed.status_code, 201, allowed.text)

    def test_admin_permanently_deletes_only_selected_inventory_and_its_history(self):
        self.login("a", "admin", "l1")
        with self.Session() as db:
            db.add(CatalogProduct(
                id="product", company_id="co", name="Paper", created_by="a", updated_by="a",
            ))
            db.commit()
        items = []
        for location_id in ("l1", "l2"):
            response = self.client.post(
                "/api/inventory", headers=self.headers,
                json=self.inventory_body(location_id=location_id, catalog_product_id="product"),
            )
            self.assertEqual(response.status_code, 201, response.text)
            items.append(response.json())
        item, other_store_item = items
        deleted = self.client.delete(
            f"/api/inventory/{item['id']}?version={item['version']}", headers=self.headers,
        )
        self.assertEqual(deleted.status_code, 204, deleted.text)
        self.assertEqual(deleted.content, b"")
        with self.Session() as db:
            self.assertIsNone(db.get(InventoryItem, item["id"]))
            self.assertIsNone(db.scalar(select(InventoryAdjustment).where(
                InventoryAdjustment.item_id == item["id"],
            )))
            self.assertIsNotNone(db.get(CatalogProduct, "product"))
            self.assertIsNotNone(db.get(InventoryItem, other_store_item["id"]))
            self.assertIsNotNone(db.scalar(select(InventoryAdjustment).where(
                InventoryAdjustment.item_id == other_store_item["id"],
            )))
        listing = self.client.get("/api/inventory?include_inactive=true").json()
        self.assertEqual([row["id"] for row in listing["items"]], [other_store_item["id"]])
        self.assertEqual(self.client.get("/api/inventory/summary").json()["active_items"], 1)
        self.assertEqual(self.client.get(f"/api/inventory/{item['id']}/history").status_code, 404)
        self.assertEqual(self.client.delete(
            f"/api/inventory/{item['id']}?version={item['version']}", headers=self.headers,
        ).status_code, 404)

    def test_inventory_delete_denies_employee_and_supervisor_direct_api_calls(self):
        item = self.client.post(
            "/api/inventory", json=self.inventory_body(), headers=self.headers,
        ).json()
        for employee, role in (("e", "employee"), ("s", "supervisor")):
            with self.subTest(role=role):
                self.login(employee, role, "l1")
                response = self.client.delete(
                    f"/api/inventory/{item['id']}?version={item['version']}", headers=self.headers,
                )
                self.assertEqual(response.status_code, 403, response.text)
        self.assertEqual(self.client.get("/api/inventory").json()["total"], 1)
        self.assertEqual(len(self.client.get(
            f"/api/inventory/{item['id']}/history",
        ).json()["adjustments"]), 1)

    def test_inventory_delete_requires_session_and_csrf(self):
        item = self.client.post(
            "/api/inventory", json=self.inventory_body(), headers=self.headers,
        ).json()
        self.login("a", "admin", "l1")
        path = f"/api/inventory/{item['id']}?version={item['version']}"
        self.assertEqual(self.client.delete(path).status_code, 403)
        self.assertEqual(self.client.delete(path, headers={"X-CSRF-Token": "wrong"}).status_code, 403)
        self.client.cookies.clear()
        self.assertEqual(self.client.delete(path, headers=self.headers).status_code, 401)
        with self.Session() as db:
            self.assertIsNotNone(db.get(InventoryItem, item["id"]))

    def test_inventory_delete_rejects_stale_version_without_removing_history(self):
        item = self.client.post(
            "/api/inventory", json=self.inventory_body(), headers=self.headers,
        ).json()
        adjusted = self.client.post(
            f"/api/inventory/{item['id']}/adjust", headers=self.headers,
            json={"version": item["version"], "mode": "add", "quantity": 2, "reason": "Received"},
        )
        self.assertEqual(adjusted.status_code, 200, adjusted.text)
        self.login("a", "admin", "l1")
        path = f"/api/inventory/{item['id']}"
        self.assertEqual(self.client.delete(path, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.delete(path + "?version=0", headers=self.headers).status_code, 422)
        self.assertEqual(self.client.delete(
            path + f"?version={item['version']}", headers=self.headers,
        ).status_code, 409)
        self.assertEqual(self.client.get("/api/inventory").json()["items"][0]["quantity"], 12)
        self.assertEqual(len(self.client.get(path + "/history").json()["adjustments"]), 2)

    def test_admin_can_delete_inactive_inventory_at_another_store(self):
        self.login("a", "admin", "l1")
        item = self.client.post(
            "/api/inventory", headers=self.headers,
            json=self.inventory_body(location_id="l2", active=False, quantity=0),
        ).json()
        response = self.client.delete(
            f"/api/inventory/{item['id']}?version={item['version']}", headers=self.headers,
        )
        self.assertEqual(response.status_code, 204, response.text)
        with self.Session() as db:
            self.assertIsNone(db.get(InventoryItem, item["id"]))

    def test_inventory_delete_cannot_cross_company_boundary(self):
        item = self.client.post(
            "/api/inventory", json=self.inventory_body(), headers=self.headers,
        ).json()
        with self.Session() as db:
            db.add(Company(id="other", name="Other", code="OTHER", password_hash="x"))
            db.flush()
            db.add(Location(id="other-store", company_id="other", name="Other", store_number="1"))
            db.add(Employee(
                id="other-admin", company_id="other", name="Other admin", pin_hash="x",
                role="admin", location_ids=[], auth_version=1,
            ))
            db.commit()
        token, csrf = create_employee_session(AuthContext("other", "other-admin", "admin", "other-store", 1))
        self.client.cookies.set("pom_session", token)
        response = self.client.delete(
            f"/api/inventory/{item['id']}?version={item['version']}", headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 404, response.text)
        with self.Session() as db:
            self.assertIsNotNone(db.get(InventoryItem, item["id"]))
            self.assertIsNotNone(db.scalar(select(InventoryAdjustment).where(
                InventoryAdjustment.item_id == item["id"],
            )))

    def test_equipment_issue_service_history_and_summary(self):
        created = self.client.post(
            "/api/equipment",
            json=self.equipment_body(),
            headers=self.headers,
        )
        self.assertEqual(created.status_code, 201, created.text)
        equipment = created.json()
        self.assertTrue(equipment["service_overdue"])

        self.login("e", "employee", "l1")
        reported = self.client.post(
            f"/api/equipment/{equipment['id']}/report-issue",
            json={"version": equipment["version"], "summary": "Paper feed error"},
            headers=self.headers,
        )
        self.assertEqual(reported.status_code, 200, reported.text)
        issue_asset = reported.json()
        self.assertEqual(issue_asset["status"], "Needs Attention")

        summary = self.client.get("/api/equipment/summary").json()
        self.assertEqual(summary["needs_attention"], 1)
        self.assertEqual(summary["service_overdue"], 1)

        denied_service = self.client.post(
            f"/api/equipment/{equipment['id']}/service-events",
            json={
                "version": issue_asset["version"],
                "event_date": datetime.now(ZoneInfo("America/New_York")).date().isoformat(),
                "event_type": "Repair",
                "summary": "Cleared feed path",
                "provider": "Service Co",
                "cost": 125,
                "status_after": "Operational",
                "next_service_date": (datetime.now(ZoneInfo("America/New_York")).date() + timedelta(days=90)).isoformat(),
            },
            headers=self.headers,
        )
        self.assertEqual(denied_service.status_code, 403)

        self.login("s", "supervisor", "l1")
        serviced = self.client.post(
            f"/api/equipment/{equipment['id']}/service-events",
            json={
                "version": issue_asset["version"],
                "event_date": datetime.now(ZoneInfo("America/New_York")).date().isoformat(),
                "event_type": "Repair",
                "summary": "Cleared feed path",
                "provider": "Service Co",
                "cost": 125,
                "status_after": "Operational",
                "next_service_date": (datetime.now(ZoneInfo("America/New_York")).date() + timedelta(days=90)).isoformat(),
            },
            headers=self.headers,
        )
        self.assertEqual(serviced.status_code, 201, serviced.text)
        serviced_asset = serviced.json()["equipment"]
        self.assertEqual(serviced_asset["status"], "Operational")
        self.assertFalse(serviced_asset["service_overdue"])

        history = self.client.get(f"/api/equipment/{equipment['id']}/history")
        self.assertEqual(history.status_code, 200, history.text)
        events = history.json()["events"]
        self.assertEqual(len(events), 2)
        self.assertEqual({event["event_type"] for event in events}, {"Issue Reported", "Repair"})

    def test_equipment_store_scope_and_admin_cross_store(self):
        self.login("s", "supervisor", "l1")
        wrong_store = self.client.post(
            "/api/equipment",
            json=self.equipment_body(location_id="l2", name="Selden Cutter"),
            headers=self.headers,
        )
        self.assertEqual(wrong_store.status_code, 403)

        self.login("a", "admin", "l1")
        allowed = self.client.post(
            "/api/equipment",
            json=self.equipment_body(location_id="l2", name="Selden Cutter"),
            headers=self.headers,
        )
        self.assertEqual(allowed.status_code, 201, allowed.text)


if __name__ == "__main__":
    unittest.main()
