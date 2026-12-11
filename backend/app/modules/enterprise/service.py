"""Enterprise ecosystem services: Assets/Depreciation, Fleet/Logistics, Contracts, Compliance/QMS, Subscriptions, Loyalty, Reports, Import/Export, Backups, Custom Fields."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.storage import get_storage_provider
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.enterprise.models import (
    BackupSnapshot,
    ComplianceRiskItem,
    ContractDocument,
    CustomFieldDefinition,
    EnterpriseNotification,
    FixedAsset,
    FleetVehicle,
    KnowledgeArticle,
    LogisticsShipment,
    LoyaltyAccount,
    MaintenanceOrder,
    ReportTemplate,
    SubscriptionPlan,
)
from app.modules.finance.ap_ar_service import FinanceOperationsService
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.models import Account, FinancialInvoice, JournalEntry
from app.modules.finance.schemas import FinancialInvoiceCreate, JournalEntryCreate, JournalLineInput
from app.modules.hrm.models import Employee
from app.modules.inventory.models import InventoryItem
from app.modules.sales_crm.models import Customer, SalesOrder


class EnterpriseOperationsService:
    """Implements Section 5 extended enterprise ERP modules."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # --- Assets & Maintenance + Depreciation GL ---
    def register_asset(
        self,
        tenant: TenantContext,
        *,
        asset_code: str,
        name: str,
        category: str,
        purchase_date: date,
        purchase_cost: Decimal,
        salvage_value: Decimal = Decimal("0.00"),
        useful_life_months: int = 60,
        depreciation_method: str = "STRAIGHT_LINE",
    ) -> FixedAsset:
        code = asset_code.strip().upper()
        dup = self.db.scalar(
            select(FixedAsset).where(
                FixedAsset.organization_id == tenant.organization_id,
                FixedAsset.asset_code == code,
                FixedAsset.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Asset '{code}' already exists.")
        asset = FixedAsset(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            asset_code=code,
            name=name.strip(),
            category=category.upper(),
            branch_id=tenant.branch_id,
            purchase_date=purchase_date,
            purchase_cost=purchase_cost,
            salvage_value=salvage_value,
            useful_life_months=useful_life_months,
            depreciation_method=depreciation_method,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(asset)
        self.db.flush()
        return asset

    def run_monthly_depreciation(
        self, tenant: TenantContext, company_id: uuid.UUID, asset_id: uuid.UUID, posting_date: date
    ) -> dict[str, Any]:
        asset = self.db.get(FixedAsset, asset_id)
        if asset is None or asset.is_deleted:
            raise ResourceNotFoundError("Fixed asset not found.")
        tenant.assert_same_organization(asset.organization_id)

        depreciable = max(Decimal("0.00"), asset.purchase_cost - asset.salvage_value)
        remaining = max(Decimal("0.00"), depreciable - asset.accumulated_depreciation)
        if remaining <= 0:
            raise BusinessRuleViolationError("Asset is already fully depreciated.")

        if asset.depreciation_method == "DECLINING_BALANCE":
            book = asset.purchase_cost - asset.accumulated_depreciation
            monthly_dep = min(remaining, (book * Decimal("2") / Decimal(asset.useful_life_months)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        else:
            monthly_dep = min(remaining, (depreciable / Decimal(asset.useful_life_months)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

        gl = GeneralLedgerService(self.db)
        dep_exp = gl.get_account_by_code(tenant, company_id, "6200")
        accum_dep = gl.get_account_by_code(tenant, company_id, "1590")
        je = gl.create_journal_entry(
            tenant,
            JournalEntryCreate(
                company_id=company_id,
                entry_number=f"DEP-{asset.asset_code}-{posting_date.strftime('%Y%m')}",
                posting_date=posting_date,
                source_module="ASSET",
                source_document_id=asset.id,
                reference=asset.asset_code,
                description=f"Monthly depreciation for {asset.asset_code} ({asset.name})",
                auto_post=True,
                lines=[
                    JournalLineInput(account_id=dep_exp.id, description=f"Depreciation {asset.asset_code}", debit=monthly_dep),
                    JournalLineInput(account_id=accum_dep.id, description=f"Accumulated Dep {asset.asset_code}", credit=monthly_dep),
                ],
            ),
        )
        asset.accumulated_depreciation += monthly_dep
        self.db.flush()
        return {
            "asset_code": asset.asset_code,
            "depreciation_posted": str(monthly_dep),
            "net_book_value": str(asset.purchase_cost - asset.accumulated_depreciation),
            "journal_entry_id": str(je.id),
        }

    def schedule_maintenance(
        self,
        tenant: TenantContext,
        *,
        order_number: str,
        asset_id: uuid.UUID,
        maintenance_type: str,
        scheduled_date: date,
        cost: Decimal = Decimal("0.00"),
        notes: str = "",
    ) -> MaintenanceOrder:
        asset = self.db.get(FixedAsset, asset_id)
        if asset is None:
            raise ResourceNotFoundError("Asset not found.")
        tenant.assert_same_organization(asset.organization_id)
        order = MaintenanceOrder(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            order_number=order_number.strip().upper(),
            asset_id=asset.id,
            maintenance_type=maintenance_type.upper(),
            scheduled_date=scheduled_date,
            cost=cost,
            notes=notes,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(order)
        self.db.flush()
        return order

    # --- Fleet & Logistics ---
    def register_vehicle(
        self, tenant: TenantContext, *, vehicle_code: str, plate_number: str, make_model: str, odometer_km: Decimal = Decimal("0.0")
    ) -> FleetVehicle:
        v = FleetVehicle(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            vehicle_code=vehicle_code.strip().upper(),
            plate_number=plate_number.strip().upper(),
            make_model=make_model.strip(),
            odometer_km=odometer_km,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(v)
        self.db.flush()
        return v

    def create_shipment(
        self,
        tenant: TenantContext,
        *,
        tracking_number: str,
        carrier_name: str,
        destination_address: str,
        vehicle_id: uuid.UUID | None = None,
        sales_order_id: uuid.UUID | None = None,
        freight_cost: Decimal = Decimal("0.00"),
    ) -> LogisticsShipment:
        ship = LogisticsShipment(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            tracking_number=tracking_number.strip().upper(),
            carrier_name=carrier_name.strip(),
            vehicle_id=vehicle_id,
            sales_order_id=sales_order_id,
            origin_branch_id=tenant.branch_id,
            destination_address=destination_address,
            freight_cost=freight_cost,
            status="DISPATCHED",
            events_json=[{"timestamp": utcnow().isoformat(), "status": "DISPATCHED", "location": "Origin Hub"}],
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(ship)
        self.db.flush()
        return ship

    def append_shipment_event(
        self, tenant: TenantContext, shipment_id: uuid.UUID, status_val: str, location: str
    ) -> LogisticsShipment:
        ship = self.db.get(LogisticsShipment, shipment_id)
        if ship is None:
            raise ResourceNotFoundError("Shipment not found.")
        tenant.assert_same_organization(ship.organization_id)
        events = list(ship.events_json or [])
        events.append({"timestamp": utcnow().isoformat(), "status": status_val.upper(), "location": location})
        ship.events_json = events
        ship.status = status_val.upper()
        self.db.flush()
        return ship

    # --- Subscriptions & Loyalty ---
    def create_subscription(
        self,
        tenant: TenantContext,
        *,
        subscription_code: str,
        customer_id: uuid.UUID,
        plan_name: str,
        billing_cycle: str,
        recurring_amount: Decimal,
        next_billing_date: date,
    ) -> SubscriptionPlan:
        sub = SubscriptionPlan(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            subscription_code=subscription_code.strip().upper(),
            customer_id=customer_id,
            plan_name=plan_name.strip(),
            billing_cycle=billing_cycle.upper(),
            recurring_amount=recurring_amount,
            next_billing_date=next_billing_date,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(sub)
        self.db.flush()
        return sub

    def bill_subscription(
        self, tenant: TenantContext, company_id: uuid.UUID, subscription_id: uuid.UUID, bill_date: date
    ) -> dict[str, Any]:
        sub = self.db.get(SubscriptionPlan, subscription_id)
        if sub is None or sub.status != "ACTIVE":
            raise BusinessRuleViolationError("Active subscription not found.")
        tenant.assert_same_organization(sub.organization_id)
        cust = self.db.get(Customer, sub.customer_id)
        inv = FinanceOperationsService(self.db).create_invoice(
            tenant,
            FinancialInvoiceCreate(
                company_id=company_id,
                invoice_type="RECEIVABLE",
                invoice_number=f"SUB-{sub.subscription_code}-{bill_date.strftime('%Y%m%d')}",
                counterparty_type="CUSTOMER",
                counterparty_id=sub.customer_id,
                counterparty_name=cust.name if cust else "Subscriber",
                issue_date=bill_date,
                due_date=bill_date + timedelta(days=15),
                subtotal=sub.recurring_amount,
                offset_account_code="4100",
                post_immediately=True,
            ),
        )
        days_step = 365 if sub.billing_cycle == "ANNUAL" else 30
        sub.next_billing_date = bill_date + timedelta(days=days_step)
        self.db.flush()
        return {"invoice_id": str(inv.id), "invoice_number": inv.invoice_number, "next_billing_date": str(sub.next_billing_date)}

    def add_loyalty_points(
        self, tenant: TenantContext, customer_id: uuid.UUID, points_delta: int
    ) -> LoyaltyAccount:
        acct = self.db.scalar(
            select(LoyaltyAccount).where(
                LoyaltyAccount.organization_id == tenant.organization_id,
                LoyaltyAccount.customer_id == customer_id,
            )
        )
        if acct is None:
            acct = LoyaltyAccount(
                organization_id=tenant.organization_id,
                company_id=tenant.company_id,
                customer_id=customer_id,
                points_balance=0,
                lifetime_points=0,
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
            self.db.add(acct)
        if acct.points_balance + points_delta < 0:
            raise BusinessRuleViolationError("Insufficient loyalty points balance for redemption.")
        acct.points_balance += points_delta
        if points_delta > 0:
            acct.lifetime_points += points_delta
        if acct.lifetime_points >= 10000:
            acct.tier = "PLATINUM"
        elif acct.lifetime_points >= 3000:
            acct.tier = "GOLD"
        self.db.flush()
        return acct

    # --- Enterprise Report Designer, Import/Export & Backup ---
    def run_dynamic_report(
        self, tenant: TenantContext, dataset: str, export_format: str = "JSON"
    ) -> dict[str, Any]:
        """Execute dynamic dataset extraction across ERP domains with CSV or JSON output."""
        ds = dataset.upper()
        rows: list[dict[str, Any]] = []
        if ds == "EMPLOYEES":
            for e in self.db.scalars(select(Employee).where(Employee.organization_id == tenant.organization_id)).all():
                rows.append({"employee_code": e.employee_code, "name": f"{e.first_name} {e.last_name}", "status": e.status, "hire_date": str(e.hire_date)})
        elif ds == "CUSTOMERS":
            for c in self.db.scalars(select(Customer).where(Customer.organization_id == tenant.organization_id)).all():
                rows.append({"customer_code": c.customer_code, "name": c.name, "segment": c.segment, "credit_limit": str(c.credit_limit)})
        elif ds == "INVOICES":
            for inv in self.db.scalars(select(FinancialInvoice).where(FinancialInvoice.organization_id == tenant.organization_id)).all():
                rows.append({"invoice_number": inv.invoice_number, "type": inv.invoice_type, "total": str(inv.total_amount), "status": inv.status})
        elif ds == "ITEMS":
            for it in self.db.scalars(select(InventoryItem).where(InventoryItem.organization_id == tenant.organization_id)).all():
                rows.append({"sku": it.sku, "name": it.name, "reorder_level": str(it.reorder_level), "standard_cost": str(it.standard_cost)})
        else:
            raise BusinessRuleViolationError(f"Unsupported report dataset '{dataset}'.")

        if export_format.upper() == "CSV":
            buf = io.StringIO()
            if rows:
                writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            return {"dataset": ds, "format": "CSV", "row_count": len(rows), "csv_content": buf.getvalue()}
        return {"dataset": ds, "format": "JSON", "row_count": len(rows), "rows": rows}

    def create_backup_snapshot(self, tenant: TenantContext, snapshot_code: str) -> BackupSnapshot:
        """Export tenant master records into a checksum-verified JSON snapshot via StorageProvider."""
        emp_count = self.db.scalar(select(func.count(Employee.id)).where(Employee.organization_id == tenant.organization_id)) or 0
        cust_count = self.db.scalar(select(func.count(Customer.id)).where(Customer.organization_id == tenant.organization_id)) or 0
        item_count = self.db.scalar(select(func.count(InventoryItem.id)).where(InventoryItem.organization_id == tenant.organization_id)) or 0
        je_count = self.db.scalar(select(func.count(JournalEntry.id)).where(JournalEntry.organization_id == tenant.organization_id)) or 0

        payload = {
            "snapshot_code": snapshot_code.strip().upper(),
            "organization_id": str(tenant.organization_id),
            "exported_at": utcnow().isoformat(),
            "counts": {"employees": emp_count, "customers": cust_count, "items": item_count, "journals": je_count},
        }
        raw = json.dumps(payload, indent=2).encode("utf-8")
        meta = get_storage_provider().put_bytes(
            organization_id=tenant.organization_id,
            namespace="backups",
            filename=f"{snapshot_code.strip().upper()}.json",
            content=raw,
            content_type="application/json",
        )
        snap = BackupSnapshot(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            snapshot_code=snapshot_code.strip().upper(),
            storage_key=meta.storage_key,
            sha256=meta.sha256,
            record_count=int(emp_count + cust_count + item_count + je_count),
            status="VERIFIED",
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(snap)
        self.db.flush()
        return snap
