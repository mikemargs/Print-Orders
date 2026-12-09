from __future__ import annotations

import os
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def utcnow() -> datetime:
    return datetime.now(UTC)


DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./data/multistore_server.db")
if DATABASE_URL.startswith("sqlite"):
    Path("data").mkdir(exist_ok=True)
    connect_args = {"check_same_thread": False}
else:
    connect_args = {}

engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    default_tax_rate: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    default_order_priority: Mapped[str] = mapped_column(String(20), default="Normal")
    default_delivery_method: Mapped[str] = mapped_column(String(20), default="Pickup")
    settings_version: Mapped[int] = mapped_column(Integer, default=1)
    password_hash: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Location(Base):
    __tablename__ = "locations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    store_number: Mapped[str] = mapped_column(String(30))
    timezone: Mapped[str] = mapped_column(String(80), default="America/New_York")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Employee(Base):
    __tablename__ = "employees"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    pin_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(20), default="employee")
    location_ids: Mapped[list] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    auth_version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class EndOfDayReport(Base):
    __tablename__ = 'end_of_day_reports'
    __table_args__ = (
        UniqueConstraint('company_id', 'location_id', 'report_date', name='uq_eod_company_store_date'),
        Index('ix_eod_company_date', 'company_id', 'report_date'),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey('companies.id'), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey('locations.id'), index=True)
    report_date: Mapped[date] = mapped_column(Date)
    data: Mapped[dict] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(ForeignKey('employees.id'))
    updated_by: Mapped[str] = mapped_column(ForeignKey('employees.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    updated_by: Mapped[str] = mapped_column(String(36), default="")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    company: Mapped[str] = mapped_column(String(180), default="")
    first_name: Mapped[str] = mapped_column(String(100), default="")
    last_name: Mapped[str] = mapped_column(String(100), default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    email: Mapped[str] = mapped_column(String(180), default="")
    address1: Mapped[str] = mapped_column(String(180), default="")
    address2: Mapped[str] = mapped_column(String(180), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    state: Mapped[str] = mapped_column(String(60), default="")
    postal_code: Mapped[str] = mapped_column(String(30), default="")
    tax_exempt: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")


class WorkOrder(Base):
    __tablename__ = "work_orders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    updated_by: Mapped[str] = mapped_column(String(36), default="")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    order_number: Mapped[str] = mapped_column(String(70), index=True)
    status: Mapped[str] = mapped_column(String(50), default="New", index=True)
    priority: Mapped[str] = mapped_column(String(30), default="Normal")
    received_date: Mapped[str] = mapped_column(String(10), default="")
    due_date: Mapped[str] = mapped_column(String(10), default="", index=True)
    assigned_to: Mapped[str] = mapped_column(String(120), default="")
    delivery_method: Mapped[str] = mapped_column(String(50), default="Pickup")
    po_number: Mapped[str] = mapped_column(String(80), default="")
    description: Mapped[str] = mapped_column(String(300), default="")
    artwork_path: Mapped[str] = mapped_column(Text, default="")
    production_notes: Mapped[str] = mapped_column(Text, default="")
    customer_notes: Mapped[str] = mapped_column(Text, default="")
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    deposit: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    paid_in_full: Mapped[bool] = mapped_column(Boolean, default=False)
    discount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    discount_mode: Mapped[str] = mapped_column(String(10), default="amount")
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    items: Mapped[list] = mapped_column(JSON, default=list)


class ArtworkFile(Base):
    __tablename__ = "artwork_files"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    work_order_id: Mapped[str] = mapped_column(ForeignKey("work_orders.id"), index=True)
    object_key: Mapped[str] = mapped_column(Text, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(160), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    uploaded_by: Mapped[str] = mapped_column(String(36), default="")
    checksum: Mapped[str] = mapped_column(String(128), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)



class SyncEvent(Base):
    __tablename__ = "sync_events"
    sequence: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[str] = mapped_column(String(36))
    change_type: Mapped[str] = mapped_column(String(20))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProcessedOperation(Base):
    __tablename__ = "processed_operations"
    __table_args__ = (UniqueConstraint("company_id", "operation_id", name="uq_processed_operation_company_operation"),)
    row_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    operation_id: Mapped[str] = mapped_column(String(36))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CustomerIssue(Base):
    __tablename__ = 'customer_issues'
    __table_args__ = (UniqueConstraint('company_id', 'reference', name='uq_issue_company_reference'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey('companies.id'), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey('customers.id'), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey('locations.id'), index=True)
    reference: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), default='Customer Service')
    priority: Mapped[str] = mapped_column(String(20), default='Normal')
    status: Mapped[str] = mapped_column(String(40), default='Open', index=True)
    assigned_employee_id: Mapped[str | None] = mapped_column(ForeignKey('employees.id'), nullable=True, index=True)
    work_order_id: Mapped[str | None] = mapped_column(ForeignKey('work_orders.id'), nullable=True)
    next_action: Mapped[str] = mapped_column(Text, default='')
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    resolution_summary: Mapped[str] = mapped_column(Text, default='')
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(36))
    updated_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)




class OperationalTask(Base):
    __tablename__ = "operational_tasks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    title: Mapped[str] = mapped_column(String(220))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Open", index=True)
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    assigned_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True)
    work_order_id: Mapped[str | None] = mapped_column(ForeignKey("work_orders.id"), nullable=True)
    customer_issue_id: Mapped[str | None] = mapped_column(ForeignKey("customer_issues.id"), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(36))
    updated_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



class Mailbox(Base):
    __tablename__ = "mailboxes"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "location_id",
            "mailbox_number",
            name="uq_mailbox_company_store_number",
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    mailbox_number: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), default="Active", index=True)
    renewal_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    balance_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    primary_id_on_file: Mapped[bool] = mapped_column(Boolean, default=False)
    secondary_id_on_file: Mapped[bool] = mapped_column(Boolean, default=False)
    form_1583_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    msa_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    forwarding_status: Mapped[str] = mapped_column(String(30), default="None")
    forwarding_address: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(36))
    updated_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



class ShippingCase(Base):
    __tablename__ = "shipping_cases"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    customer_issue_id: Mapped[str | None] = mapped_column(ForeignKey("customer_issues.id"), nullable=True, index=True)
    tracking_number: Mapped[str] = mapped_column(String(120), index=True)
    carrier: Mapped[str] = mapped_column(String(60), default="UPS")
    service_level: Mapped[str] = mapped_column(String(120), default="")
    case_type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(40), default="Open", index=True)
    ship_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    promised_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    delivered_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    carrier_reference: Mapped[str] = mapped_column(String(160), default="")
    amount_requested: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    amount_approved: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    next_action: Mapped[str] = mapped_column(Text, default="")
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(36))
    updated_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



class OperationsChecklistTemplate(Base):
    __tablename__ = "operations_checklist_templates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    title: Mapped[str] = mapped_column(String(220))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(40), default="Daily")
    active_days: Mapped[list] = mapped_column(JSON, default=lambda: [0, 1, 2, 3, 4, 5, 6])
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(36))
    updated_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OperationsChecklistCompletion(Base):
    __tablename__ = "operations_checklist_completions"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "template_id",
            "location_id",
            "checklist_date",
            name="uq_ops_completion_template_store_date",
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    template_id: Mapped[str] = mapped_column(ForeignKey("operations_checklist_templates.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    checklist_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(20))
    notes: Mapped[str] = mapped_column(Text, default="")
    completed_by: Mapped[str] = mapped_column(ForeignKey("employees.id"))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    version: Mapped[int] = mapped_column(Integer, default=1)





class CatalogProduct(Base):
    __tablename__ = "catalog_products"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "source_item_code",
            name="uq_catalog_company_item_code",
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    source_item_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    category: Mapped[str] = mapped_column(String(120), default="General")
    name: Mapped[str] = mapped_column(String(220))
    unit: Mapped[str] = mapped_column(String(40), default="ea")
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    manual_price: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(80))
    updated_by: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CatalogPriceTier(Base):
    __tablename__ = "catalog_price_tiers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    product_id: Mapped[str] = mapped_column(
        ForeignKey("catalog_products.id", ondelete="CASCADE"),
        index=True,
    )
    min_qty: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    max_qty: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=0)
    price_unit: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=1)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class CatalogImportBatch(Base):
    __tablename__ = "catalog_import_batches"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "source_key",
            name="uq_catalog_import_company_source",
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    source_key: Mapped[str] = mapped_column(String(120))
    source_name: Mapped[str] = mapped_column(String(255))
    product_count: Mapped[int] = mapped_column(Integer)
    price_row_count: Mapped[int] = mapped_column(Integer)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    name: Mapped[str] = mapped_column(String(220), index=True)
    sku: Mapped[str] = mapped_column(String(100), default="")
    category: Mapped[str] = mapped_column(String(80), default="General")
    unit: Mapped[str] = mapped_column(String(40), default="each")
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    reorder_point: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    target_stock: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    cost_per_unit: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    vendor: Mapped[str] = mapped_column(String(180), default="")
    vendor_sku: Mapped[str] = mapped_column(String(120), default="")
    catalog_product_id: Mapped[str | None] = mapped_column(
        ForeignKey("catalog_products.id"),
        nullable=True,
        index=True,
    )
    notes: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(36))
    updated_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InventoryAdjustment(Base):
    __tablename__ = "inventory_adjustments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    item_id: Mapped[str] = mapped_column(ForeignKey("inventory_items.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    change_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    resulting_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    reason: Mapped[str] = mapped_column(String(60))
    notes: Mapped[str] = mapped_column(Text, default="")
    adjusted_by: Mapped[str] = mapped_column(ForeignKey("employees.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EquipmentAsset(Base):
    __tablename__ = "equipment_assets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    name: Mapped[str] = mapped_column(String(220))
    category: Mapped[str] = mapped_column(String(80), default="Equipment")
    asset_tag: Mapped[str] = mapped_column(String(100), default="")
    manufacturer: Mapped[str] = mapped_column(String(120), default="")
    model: Mapped[str] = mapped_column(String(160), default="")
    serial_number: Mapped[str] = mapped_column(String(160), default="")
    status: Mapped[str] = mapped_column(String(40), default="Operational", index=True)
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    warranty_expiration: Mapped[date | None] = mapped_column(Date, nullable=True)
    vendor: Mapped[str] = mapped_column(String(180), default="")
    service_provider: Mapped[str] = mapped_column(String(180), default="")
    next_service_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(36))
    updated_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EquipmentServiceEvent(Base):
    __tablename__ = "equipment_service_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    equipment_id: Mapped[str] = mapped_column(ForeignKey("equipment_assets.id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), index=True)
    event_date: Mapped[date] = mapped_column(Date)
    event_type: Mapped[str] = mapped_column(String(60))
    summary: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(String(180), default="")
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    recorded_by: Mapped[str] = mapped_column(ForeignKey("employees.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class IssueActivity(Base):
    __tablename__ = 'issue_activities'
    __table_args__ = (UniqueConstraint('company_id', 'operation_id', name='uq_issue_activity_operation'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey('companies.id'), index=True)
    issue_id: Mapped[str] = mapped_column(ForeignKey('customer_issues.id'), index=True)
    activity_type: Mapped[str] = mapped_column(String(30))
    channel: Mapped[str | None] = mapped_column(String(30), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    author_employee_id: Mapped[str] = mapped_column(ForeignKey('employees.id'))
    author_name: Mapped[str] = mapped_column(String(120))
    summary: Mapped[str] = mapped_column(Text)
    changed_fields: Mapped[dict] = mapped_column(JSON, default=dict)
    operation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    request_payload: Mapped[dict] = mapped_column(JSON, default=dict)

Index("ix_issue_company_store_status", CustomerIssue.company_id, CustomerIssue.location_id, CustomerIssue.status)
Index("ix_issue_activity_timeline", IssueActivity.issue_id, IssueActivity.occurred_at, IssueActivity.recorded_at)

Index("ix_tasks_company_location_status", OperationalTask.company_id, OperationalTask.location_id, OperationalTask.status)

Index("ix_mailboxes_company_store_status", Mailbox.company_id, Mailbox.location_id, Mailbox.status)

Index("ix_shipping_company_store_status", ShippingCase.company_id, ShippingCase.location_id, ShippingCase.status)

Index("ix_ops_template_company_store_active", OperationsChecklistTemplate.company_id, OperationsChecklistTemplate.location_id, OperationsChecklistTemplate.active)
Index("ix_ops_completion_company_store_date", OperationsChecklistCompletion.company_id, OperationsChecklistCompletion.location_id, OperationsChecklistCompletion.checklist_date)

Index("ix_inventory_company_store_active", InventoryItem.company_id, InventoryItem.location_id, InventoryItem.active)
Index("ix_inventory_company_name", InventoryItem.company_id, InventoryItem.name)
Index("ix_inventory_adjustment_item_time", InventoryAdjustment.item_id, InventoryAdjustment.created_at)
Index("ix_equipment_company_store_status", EquipmentAsset.company_id, EquipmentAsset.location_id, EquipmentAsset.status)
Index("ix_equipment_next_service", EquipmentAsset.company_id, EquipmentAsset.next_service_date)
Index("ix_equipment_service_asset_date", EquipmentServiceEvent.equipment_id, EquipmentServiceEvent.event_date)

Index("ix_catalog_company_active_category", CatalogProduct.company_id, CatalogProduct.active, CatalogProduct.category)
Index("ix_catalog_company_name", CatalogProduct.company_id, CatalogProduct.name)
Index("ix_catalog_tier_product", CatalogPriceTier.company_id, CatalogPriceTier.product_id, CatalogPriceTier.sort_order)
Index("ix_inventory_catalog_product", InventoryItem.company_id, InventoryItem.catalog_product_id)
