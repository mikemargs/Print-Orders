"""Production-engine smoke check used by GitHub Actions after Alembic upgrade."""

from __future__ import annotations

import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from app.auth_context import AuthContext
from app.database import (
    Company,
    Customer,
    Employee,
    EndOfDayReport,
    InventoryAdjustment,
    InventoryItem,
    Location,
    SessionLocal,
    SyncEvent,
    WorkOrder,
    engine,
)
from app.routers.end_of_day import get_report, save_report
from app.routers.inventory import create_inventory_item
from app.schemas.assets import InventoryItemCreate
from app.schemas.end_of_day import EndOfDaySave
from app.services.records import create_or_update_customer, create_or_update_order
from fastapi import Response
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError


def end_of_day_smoke() -> None:
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            with SessionLocal(bind=connection, join_transaction_mode="create_savepoint") as db:
                company_id, location_id, employee_id = (str(uuid.uuid4()) for _ in range(3))
                db.add(Company(id=company_id, name="EOD CI", code=f"EOD-{uuid.uuid4().hex}", password_hash="x"))
                db.flush()
                db.add(Location(id=location_id, company_id=company_id, name="CI Store", store_number="CI"))
                db.add(Employee(id=employee_id, company_id=company_id, name="CI Admin", pin_hash="x", role="admin"))
                db.commit()
                auth = AuthContext(company_id, employee_id, "admin", location_id, 1)
                day = date(2026, 12, 9)
                body = EndOfDaySave(version=0, data={"register_deposits": [{"cash": "12.50"}, {}, {}]})
                response = Response()
                saved = save_report(location_id, day, body, response, auth, db)
                if response.status_code != 201 or saved["data"]["register_deposits"][0]["cash"] != "12.50":
                    raise AssertionError("End of Day save must preserve exact decimal values")
                duplicate = save_report(location_id, day, body, Response(), auth, db)
                if duplicate.status_code != 409:
                    raise AssertionError("A second creator must review the existing daily report")
                updated = save_report(location_id, day, EndOfDaySave(version=1, data={"person_responsible": "CI Admin"}), Response(), auth, db)
                if updated["version"] != 2 or get_report(location_id, day, auth, db)["report"]["data"]["person_responsible"] != "CI Admin":
                    raise AssertionError("End of Day updates must survive reopening")
                with db.begin_nested():
                    try:
                        with db.begin_nested():
                            db.add(EndOfDayReport(id=str(uuid.uuid4()), company_id=company_id, location_id=location_id, report_date=day, data={}, created_by=employee_id, updated_by=employee_id))
                            db.flush()
                    except IntegrityError:
                        pass
                    else:
                        raise AssertionError("The database must prevent duplicate store/date reports")
        finally:
            transaction.rollback()


def inventory_smoke() -> None:
    # Let the real route commit inside a savepoint while the outer transaction
    # rolls back all smoke-test data, including when an assertion fails.
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            with SessionLocal(bind=connection, join_transaction_mode="create_savepoint") as db:
                company_id, location_id, employee_id = (str(uuid.uuid4()) for _ in range(3))
                db.add(
                    Company(
                        id=company_id,
                        name="Inventory CI",
                        code=f"CI-{uuid.uuid4().hex}",
                        password_hash="x",
                    )
                )
                db.flush()
                db.add(
                    Location(
                        id=location_id, company_id=company_id, name="CI Store", store_number="CI"
                    )
                )
                db.add(
                    Employee(
                        id=employee_id,
                        company_id=company_id,
                        name="CI Admin",
                        pin_hash="x",
                        role="admin",
                        location_ids=[],
                    )
                )
                db.flush()
                auth = AuthContext(company_id, employee_id, "admin", location_id, 1)
                for quantity in (Decimal("10.5"), Decimal(0)):
                    item = create_inventory_item(
                        InventoryItemCreate(
                            location_id=location_id, name="CI paper", quantity=quantity
                        ),
                        auth=auth,
                        db=db,
                    )
                    saved = db.get(InventoryItem, item["id"])
                    assert saved.quantity == quantity
                    adjustments = db.scalars(
                        select(InventoryAdjustment).where(InventoryAdjustment.item_id == item["id"])
                    ).all()
                    assert len(adjustments) == (1 if quantity > 0 else 0)
                    if adjustments:
                        assert adjustments[0].change_amount == quantity
                        assert adjustments[0].resulting_quantity == quantity
                        assert adjustments[0].adjusted_by == employee_id
        finally:
            transaction.rollback()


def main() -> None:
    if engine.dialect.name != "postgresql":
        raise SystemExit(f"PostgreSQL smoke test requires PostgreSQL; got {engine.dialect.name!r}")

    company_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    employee_id = str(uuid.uuid4())
    customer_id = str(uuid.uuid4())
    order_id = str(uuid.uuid4())
    code = f"CI-{uuid.uuid4().hex[:12].upper()}"

    with SessionLocal() as db:
        try:
            db.add(
                Company(
                    id=company_id,
                    name="CI PostgreSQL Smoke",
                    code=code,
                    password_hash="not-used-in-smoke-test",
                    active=True,
                    default_tax_rate=Decimal("8.625"),
                )
            )
            db.add(
                Location(
                    id=location_id,
                    company_id=company_id,
                    name="CI Store",
                    store_number="CI01",
                    active=True,
                )
            )
            db.flush()

            auth = AuthContext(company_id, employee_id, "admin", location_id, 1)
            create_or_update_customer(db, auth, customer_id, 0, {})
            order = create_or_update_order(
                db,
                auth,
                order_id,
                0,
                {
                    "customer_id": customer_id,
                    "location_id": location_id,
                    "status": "New",
                    "priority": "Normal",
                    "received_date": "2026-10-03",
                    "items": [{"item_name": "Poster", "quantity": 1, "unit_price": "100"}],
                },
            )
            for model, record_id, field in [(Customer, customer_id, "phone"), (WorkOrder, order_id, "customer_notes")]:
                try:
                    with db.begin_nested():
                        db.execute(update(model).where(model.id == record_id).values({field: "private data"}))
                except IntegrityError:
                    pass
                else:
                    raise AssertionError(f"Database allowed removed customer field: {field}")

            if Decimal(order.total) != Decimal("108.63"):
                raise AssertionError(f"Unexpected PostgreSQL total: {order.total!r}")

            updated = create_or_update_order(
                db,
                auth,
                order_id,
                1,
                {"description": "FOR UPDATE path exercised"},
            )
            if updated.version != 2:
                raise AssertionError(f"Expected version 2, got {updated.version}")

            paid = create_or_update_order(db, auth, order_id, 2, {"paid_in_full": True, "deposit": 25})
            if not paid.paid_in_full or paid.balance != 0 or paid.deposit != Decimal(25):
                raise AssertionError("Paid-in-full status must zero the balance and preserve the deposit")

            # SessionLocal intentionally disables autoflush, so persist the final
            # pending SyncEvent before asserting database-visible event count.
            db.flush()
            events = db.scalar(
                select(func.count())
                .select_from(SyncEvent)
                .where(SyncEvent.company_id == company_id)
            )
            if events != 4:
                raise AssertionError(f"Expected 4 sync events, got {events}")
        finally:
            db.rollback()

    inventory_smoke()
    end_of_day_smoke()
    print("PostgreSQL application and inventory smoke tests passed")


if __name__ == "__main__":
    main()
