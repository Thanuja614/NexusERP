"""Inventory & Warehouse domain engine: WAC valuation, batches/serials, transfers, reservations, and reconciliation."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    BusinessRuleViolationError,
    ConflictError,
    InsufficientStockError,
    ResourceNotFoundError,
)
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.schemas import JournalEntryCreate, JournalLineInput
from app.modules.inventory.models import (
    InventoryItem,
    InventoryReconciliation,
    ProductCategory,
    SerialNumber,
    StockBatch,
    StockLevel,
    StockMovement,
    StockTransfer,
    Warehouse,
)
from app.modules.inventory.schemas import (
    CategoryCreate,
    InventoryItemCreate,
    ReconciliationCreate,
    StockAdjustmentRequest,
    StockTransferCreate,
    WarehouseCreate,
)


class InventoryService:
    """Manages real-time multi-warehouse stock, valuation, traceability, and reconciliations."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_warehouse(
        self, tenant: TenantContext, payload: WarehouseCreate, *, is_sample_data: bool = False
    ) -> Warehouse:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(Warehouse).where(
                Warehouse.organization_id == tenant.organization_id,
                Warehouse.code == code,
                Warehouse.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Warehouse '{code}' already exists.")
        wh = Warehouse(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            branch_id=payload.branch_id,
            code=code,
            name=payload.name.strip(),
            warehouse_type=payload.warehouse_type.upper(),
            address=payload.address,
            total_capacity_units=payload.total_capacity_units,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(wh)
        self.db.flush()
        return wh

    def create_category(
        self, tenant: TenantContext, payload: CategoryCreate, *, is_sample_data: bool = False
    ) -> ProductCategory:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(ProductCategory).where(
                ProductCategory.organization_id == tenant.organization_id,
                ProductCategory.code == code,
                ProductCategory.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Category '{code}' already exists.")
        cat = ProductCategory(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            parent_category_id=payload.parent_category_id,
            valuation_method=payload.valuation_method,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(cat)
        self.db.flush()
        return cat

    def create_item(
        self, tenant: TenantContext, payload: InventoryItemCreate, *, is_sample_data: bool = False
    ) -> InventoryItem:
        sku = payload.sku.strip().upper()
        dup = self.db.scalar(
            select(InventoryItem).where(
                InventoryItem.organization_id == tenant.organization_id,
                InventoryItem.sku == sku,
                InventoryItem.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"SKU '{sku}' already exists.")
        barcode = (payload.barcode or f"NX-{sku}").strip().upper()
        item = InventoryItem(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            category_id=payload.category_id,
            sku=sku,
            barcode=barcode,
            name=payload.name.strip(),
            item_type=payload.item_type.upper(),
            uom=payload.uom.upper(),
            track_batches=payload.track_batches,
            track_serials=payload.track_serials,
            reorder_level=payload.reorder_level,
            reorder_quantity=payload.reorder_quantity,
            standard_cost=payload.standard_cost,
            default_sale_price=payload.default_sale_price,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def _get_or_create_stock_level(
        self,
        tenant: TenantContext,
        item_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        batch_id: uuid.UUID | None,
        company_id: uuid.UUID | None,
        *,
        is_sample_data: bool = False,
    ) -> StockLevel:
        level = self.db.scalar(
            select(StockLevel).where(
                StockLevel.organization_id == tenant.organization_id,
                StockLevel.item_id == item_id,
                StockLevel.warehouse_id == warehouse_id,
                StockLevel.batch_id == batch_id,
            )
        )
        if level is None:
            level = StockLevel(
                organization_id=tenant.organization_id,
                company_id=company_id,
                item_id=item_id,
                warehouse_id=warehouse_id,
                batch_id=batch_id,
                quantity_on_hand=Decimal("0.000"),
                quantity_reserved=Decimal("0.000"),
                weighted_avg_cost=Decimal("0.0000"),
                is_sample_data=is_sample_data,
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
            self.db.add(level)
            self.db.flush()
        return level

    def adjust_stock(
        self,
        tenant: TenantContext,
        payload: StockAdjustmentRequest,
        *,
        is_sample_data: bool = False,
    ) -> StockMovement:
        """Apply a stock receipt, issue, or adjustment with WAC valuation and batch/serial validation."""
        item = self.db.get(InventoryItem, payload.item_id)
        wh = self.db.get(Warehouse, payload.warehouse_id)
        if item is None or item.is_deleted or wh is None or wh.is_deleted:
            raise ResourceNotFoundError("Inventory item or warehouse not found.")
        tenant.assert_same_organization(item.organization_id)
        tenant.assert_same_organization(wh.organization_id)

        if payload.quantity_delta == 0:
            raise BusinessRuleViolationError("Stock adjustment quantity_delta cannot be zero.")

        batch_id: uuid.UUID | None = None
        if item.track_batches and payload.quantity_delta > 0 and not payload.batch_number:
            raise BusinessRuleViolationError(f"Item '{item.sku}' requires a batch_number on receipt.")
        if payload.batch_number:
            batch = self.db.scalar(
                select(StockBatch).where(
                    StockBatch.organization_id == tenant.organization_id,
                    StockBatch.item_id == item.id,
                    StockBatch.batch_number == payload.batch_number.strip().upper(),
                )
            )
            if batch is None:
                batch = StockBatch(
                    organization_id=tenant.organization_id,
                    company_id=wh.company_id,
                    item_id=item.id,
                    batch_number=payload.batch_number.strip().upper(),
                    expiry_date=payload.expiry_date,
                    unit_cost=payload.unit_cost or item.standard_cost,
                    is_sample_data=is_sample_data,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
                self.db.add(batch)
                self.db.flush()
            batch_id = batch.id

        if item.track_serials and payload.serial_codes:
            if Decimal(len(payload.serial_codes)) != abs(payload.quantity_delta):
                raise BusinessRuleViolationError("Count of serial_codes must equal absolute quantity_delta.")
            if payload.quantity_delta > 0:
                for sc in payload.serial_codes:
                    self.db.add(
                        SerialNumber(
                            organization_id=tenant.organization_id,
                            company_id=wh.company_id,
                            item_id=item.id,
                            warehouse_id=wh.id,
                            batch_id=batch_id,
                            serial_code=sc.strip().upper(),
                            status="IN_STOCK",
                            is_sample_data=is_sample_data,
                            created_by=tenant.user_id,
                            updated_by=tenant.user_id,
                        )
                    )
            else:
                for sc in payload.serial_codes:
                    sn = self.db.scalar(
                        select(SerialNumber).where(
                            SerialNumber.organization_id == tenant.organization_id,
                            SerialNumber.item_id == item.id,
                            SerialNumber.serial_code == sc.strip().upper(),
                            SerialNumber.status == "IN_STOCK",
                        )
                    )
                    if sn is None:
                        raise InsufficientStockError(f"Serial '{sc}' is not available in stock.")
                    sn.status = "ISSUED"

        if payload.quantity_delta > 0:
            level = self._get_or_create_stock_level(
                tenant, item.id, wh.id, batch_id, wh.company_id, is_sample_data=is_sample_data
            )
            effective_cost = (
                payload.unit_cost
                if payload.unit_cost is not None
                else (level.weighted_avg_cost if level.weighted_avg_cost > 0 else item.standard_cost)
            )
            old_val = level.quantity_on_hand * level.weighted_avg_cost
            add_val = payload.quantity_delta * effective_cost
            new_qty = level.quantity_on_hand + payload.quantity_delta
            level.weighted_avg_cost = (
                ((old_val + add_val) / new_qty).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                if new_qty > 0
                else effective_cost
            )
            level.quantity_on_hand = new_qty
            item.standard_cost = level.weighted_avg_cost
            total_cost = (payload.quantity_delta * effective_cost).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        else:
            issue_qty = abs(payload.quantity_delta)
            stmt = select(StockLevel).where(
                StockLevel.organization_id == tenant.organization_id,
                StockLevel.item_id == item.id,
                StockLevel.warehouse_id == wh.id,
                StockLevel.quantity_on_hand > 0,
            )
            if batch_id is not None:
                stmt = stmt.where(StockLevel.batch_id == batch_id)
            else:
                stmt = stmt.order_by(StockLevel.created_at.asc())
            levels = list(self.db.scalars(stmt).all())

            total_on_hand = sum((Decimal(lvl.quantity_on_hand) for lvl in levels), Decimal("0.000"))
            total_reserved = sum((Decimal(lvl.quantity_reserved) for lvl in levels), Decimal("0.000"))
            total_available = total_on_hand - total_reserved
            if total_on_hand < issue_qty:
                raise InsufficientStockError(
                    f"Insufficient stock for SKU '{item.sku}' in warehouse '{wh.code}': on hand {total_on_hand}, requested {issue_qty}."
                )
            if payload.source_module != "SALES_DELIVERY" and total_available < issue_qty:
                raise InsufficientStockError(
                    f"Stock for SKU '{item.sku}' is reserved: unreserved available {total_available}, requested {issue_qty}."
                )

            remaining_to_deduct = issue_qty
            accum_cost = Decimal("0.00")
            consumed_batch_id = batch_id
            for lvl in levels:
                if remaining_to_deduct <= 0:
                    break
                take = min(Decimal(lvl.quantity_on_hand), remaining_to_deduct)
                lvl.quantity_on_hand -= take
                if payload.source_module == "SALES_DELIVERY" and lvl.quantity_reserved > 0:
                    lvl.quantity_reserved = max(Decimal("0.000"), lvl.quantity_reserved - take)
                unit_c = lvl.weighted_avg_cost or item.standard_cost
                accum_cost += take * unit_c
                if consumed_batch_id is None and lvl.batch_id is not None:
                    consumed_batch_id = lvl.batch_id
                remaining_to_deduct -= take

            batch_id = consumed_batch_id
            effective_cost = (accum_cost / issue_qty).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            total_cost = accum_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        movement = StockMovement(
            organization_id=tenant.organization_id,
            company_id=wh.company_id,
            item_id=item.id,
            warehouse_id=wh.id,
            batch_id=batch_id,
            movement_type=payload.movement_type,
            quantity_delta=payload.quantity_delta,
            unit_cost=effective_cost,
            total_cost=total_cost,
            source_module=payload.source_module.upper(),
            reference_number=payload.reference_number,
            notes=payload.notes,
            movement_at=utcnow(),
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(movement)
        self.db.flush()
        return movement

    def reserve_stock(
        self, tenant: TenantContext, item_id: uuid.UUID, warehouse_id: uuid.UUID, quantity: Decimal
    ) -> StockLevel:
        levels = list(
            self.db.scalars(
                select(StockLevel)
                .where(
                    StockLevel.organization_id == tenant.organization_id,
                    StockLevel.item_id == item_id,
                    StockLevel.warehouse_id == warehouse_id,
                    StockLevel.quantity_on_hand > StockLevel.quantity_reserved,
                )
                .order_by(StockLevel.created_at.asc())
            ).all()
        )
        total_avail = sum((Decimal(lvl.quantity_on_hand - lvl.quantity_reserved) for lvl in levels), Decimal("0.000"))
        if total_avail < quantity:
            raise InsufficientStockError(
                f"Insufficient available stock to reserve {quantity} units (available: {total_avail})."
            )
        remaining = quantity
        last_level = levels[0]
        for lvl in levels:
            if remaining <= 0:
                break
            avail = lvl.quantity_on_hand - lvl.quantity_reserved
            take = min(avail, remaining)
            lvl.quantity_reserved += take
            remaining -= take
            last_level = lvl
        self.db.flush()
        return last_level

    def release_reservation(
        self, tenant: TenantContext, item_id: uuid.UUID, warehouse_id: uuid.UUID, quantity: Decimal
    ) -> None:
        levels = list(
            self.db.scalars(
                select(StockLevel)
                .where(
                    StockLevel.organization_id == tenant.organization_id,
                    StockLevel.item_id == item_id,
                    StockLevel.warehouse_id == warehouse_id,
                    StockLevel.quantity_reserved > 0,
                )
                .order_by(StockLevel.created_at.asc())
            ).all()
        )
        remaining = quantity
        for lvl in levels:
            if remaining <= 0:
                break
            release = min(lvl.quantity_reserved, remaining)
            lvl.quantity_reserved -= release
            remaining -= release
        self.db.flush()

    def create_transfer(
        self, tenant: TenantContext, payload: StockTransferCreate
    ) -> StockTransfer:
        if payload.from_warehouse_id == payload.to_warehouse_id:
            raise BusinessRuleViolationError("Source and destination warehouses must differ.")
        from_wh = self.db.get(Warehouse, payload.from_warehouse_id)
        to_wh = self.db.get(Warehouse, payload.to_warehouse_id)
        if from_wh is None or to_wh is None:
            raise ResourceNotFoundError("Warehouse not found.")
        tenant.assert_same_organization(from_wh.organization_id)
        tenant.assert_same_organization(to_wh.organization_id)

        serialized_items = []
        for line in payload.items:
            req_batch_num = None
            if line.batch_id is not None:
                b_obj = self.db.get(StockBatch, line.batch_id)
                req_batch_num = b_obj.batch_number if b_obj else None
            mv = self.adjust_stock(
                tenant,
                StockAdjustmentRequest(
                    item_id=line.item_id,
                    warehouse_id=from_wh.id,
                    quantity_delta=-line.quantity,
                    batch_number=req_batch_num,
                    movement_type="ISSUE",
                    source_module="STOCK_TRANSFER_OUT",
                    reference_number=payload.transfer_number,
                ),
            )
            out_batch_num = req_batch_num
            if out_batch_num is None and mv.batch_id is not None:
                b_obj = self.db.get(StockBatch, mv.batch_id)
                out_batch_num = b_obj.batch_number if b_obj else None
            serialized_items.append(
                {
                    "item_id": str(line.item_id),
                    "quantity": str(line.quantity),
                    "unit_cost": str(mv.unit_cost),
                    "batch_number": out_batch_num,
                }
            )

        transfer = StockTransfer(
            organization_id=tenant.organization_id,
            company_id=from_wh.company_id,
            transfer_number=payload.transfer_number.strip().upper(),
            from_warehouse_id=from_wh.id,
            to_warehouse_id=to_wh.id,
            status="IN_TRANSIT",
            items_json=serialized_items,
            dispatched_at=utcnow(),
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(transfer)
        self.db.flush()
        return transfer

    def receive_transfer(self, tenant: TenantContext, transfer_id: uuid.UUID) -> StockTransfer:
        transfer = self.db.get(StockTransfer, transfer_id)
        if transfer is None or transfer.is_deleted:
            raise ResourceNotFoundError("Stock transfer not found.")
        tenant.assert_same_organization(transfer.organization_id)
        if transfer.status != "IN_TRANSIT":
            raise BusinessRuleViolationError("Stock transfer has already been received.")

        for line in transfer.items_json:
            self.adjust_stock(
                tenant,
                StockAdjustmentRequest(
                    item_id=uuid.UUID(line["item_id"]),
                    warehouse_id=transfer.to_warehouse_id,
                    quantity_delta=Decimal(line["quantity"]),
                    unit_cost=Decimal(line["unit_cost"]),
                    batch_number=line.get("batch_number"),
                    movement_type="RECEIPT",
                    source_module="STOCK_TRANSFER_IN",
                    reference_number=transfer.transfer_number,
                ),
            )
        transfer.status = "RECEIVED"
        transfer.received_at = utcnow()
        self.db.flush()
        return transfer

    def reconcile_inventory(
        self, tenant: TenantContext, payload: ReconciliationCreate
    ) -> InventoryReconciliation:
        wh = self.db.get(Warehouse, payload.warehouse_id)
        if wh is None or wh.is_deleted:
            raise ResourceNotFoundError("Warehouse not found.")
        tenant.assert_same_organization(wh.organization_id)

        variance_rows = []
        net_value_delta = Decimal("0.00")
        for line in payload.lines:
            on_hand = self.db.scalar(
                select(func.coalesce(func.sum(StockLevel.quantity_on_hand), 0)).where(
                    StockLevel.organization_id == tenant.organization_id,
                    StockLevel.item_id == line.item_id,
                    StockLevel.warehouse_id == wh.id,
                )
            ) or Decimal("0.000")
            on_hand_dec = Decimal(str(on_hand))
            qty_diff = line.counted_quantity - on_hand_dec
            if qty_diff != 0:
                mv = self.adjust_stock(
                    tenant,
                    StockAdjustmentRequest(
                        item_id=line.item_id,
                        warehouse_id=wh.id,
                        quantity_delta=qty_diff,
                        movement_type="ADJUSTMENT",
                        source_module="INVENTORY_RECONCILIATION",
                        reference_number=payload.reconciliation_number,
                        notes=f"Physical cycle count: system {on_hand_dec} -> counted {line.counted_quantity}",
                    ),
                )
                signed_val = mv.total_cost if qty_diff > 0 else -mv.total_cost
                net_value_delta += signed_val
            variance_rows.append(
                {
                    "item_id": str(line.item_id),
                    "system_qty": str(on_hand_dec),
                    "counted_qty": str(line.counted_quantity),
                    "variance_qty": str(qty_diff),
                }
            )

        je_id = None
        if payload.post_to_gl and net_value_delta != 0:
            gl = GeneralLedgerService(self.db)
            inv_acct = gl.get_account_by_code(tenant, payload.company_id, "1200")
            cogs_acct = gl.get_account_by_code(tenant, payload.company_id, "5000")
            abs_val = abs(net_value_delta).quantize(Decimal("0.01"))
            lines = (
                [
                    JournalLineInput(account_id=inv_acct.id, description="Inventory count surplus", debit=abs_val),
                    JournalLineInput(account_id=cogs_acct.id, description="Inventory count gain", credit=abs_val),
                ]
                if net_value_delta > 0
                else [
                    JournalLineInput(account_id=cogs_acct.id, description="Inventory shrinkage", debit=abs_val),
                    JournalLineInput(account_id=inv_acct.id, description="Inventory count write-off", credit=abs_val),
                ]
            )
            je = gl.create_journal_entry(
                tenant,
                JournalEntryCreate(
                    company_id=payload.company_id,
                    entry_number=f"RECON-{payload.reconciliation_number.strip().upper()}",
                    posting_date=payload.reconciliation_date,
                    source_module="INVENTORY",
                    reference=payload.reconciliation_number,
                    description=f"Inventory reconciliation variance for {wh.code}",
                    auto_post=True,
                    lines=lines,
                ),
            )
            je_id = je.id

        recon = InventoryReconciliation(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            reconciliation_number=payload.reconciliation_number.strip().upper(),
            warehouse_id=wh.id,
            reconciliation_date=payload.reconciliation_date,
            status="COMPLETED",
            lines_json=variance_rows,
            journal_entry_id=je_id,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(recon)
        self.db.flush()
        return recon

    def get_reorder_alerts(self, tenant: TenantContext) -> list[dict[str, Any]]:
        """Identify items whose net available stock is at or below reorder_level."""
        items = list(
            self.db.scalars(
                select(InventoryItem).where(
                    InventoryItem.organization_id == tenant.organization_id,
                    InventoryItem.is_active.is_(True),
                    InventoryItem.is_deleted.is_(False),
                )
            ).all()
        )
        alerts = []
        for item in items:
            totals = self.db.execute(
                select(
                    func.coalesce(func.sum(StockLevel.quantity_on_hand), 0),
                    func.coalesce(func.sum(StockLevel.quantity_reserved), 0),
                ).where(
                    StockLevel.organization_id == tenant.organization_id,
                    StockLevel.item_id == item.id,
                )
            ).one()
            on_hand = Decimal(str(totals[0]))
            reserved = Decimal(str(totals[1]))
            available = on_hand - reserved
            if available <= item.reorder_level:
                alerts.append(
                    {
                        "item_id": str(item.id),
                        "sku": item.sku,
                        "name": item.name,
                        "on_hand": str(on_hand),
                        "reserved": str(reserved),
                        "available": str(available),
                        "reorder_level": str(item.reorder_level),
                        "recommended_order_qty": str(item.reorder_quantity),
                    }
                )
        return alerts

    def get_valuation_summary(self, tenant: TenantContext) -> dict[str, Any]:
        """Compute total inventory valuation by warehouse and capacity utilization."""
        rows = self.db.execute(
            select(
                Warehouse.id,
                Warehouse.code,
                Warehouse.name,
                Warehouse.total_capacity_units,
                func.coalesce(func.sum(StockLevel.quantity_on_hand), 0).label("units"),
                func.coalesce(
                    func.sum(StockLevel.quantity_on_hand * StockLevel.weighted_avg_cost), 0
                ).label("value"),
            )
            .outerjoin(StockLevel, StockLevel.warehouse_id == Warehouse.id)
            .where(Warehouse.organization_id == tenant.organization_id, Warehouse.is_deleted.is_(False))
            .group_by(Warehouse.id, Warehouse.code, Warehouse.name, Warehouse.total_capacity_units)
        ).all()
        warehouses = []
        total_value = Decimal("0.00")
        for r in rows:
            units = Decimal(str(r.units)).quantize(Decimal("0.001"))
            val = Decimal(str(r.value)).quantize(Decimal("0.01"))
            cap = Decimal(str(r.total_capacity_units))
            util = float((units / cap) * 100) if cap > 0 else 0.0
            total_value += val
            warehouses.append(
                {
                    "warehouse_id": str(r.id),
                    "code": r.code,
                    "name": r.name,
                    "units_on_hand": str(units),
                    "capacity_units": str(cap),
                    "utilization_percent": round(util, 2),
                    "valuation": str(val),
                }
            )
        return {"total_inventory_value": str(total_value), "warehouses": warehouses}

    def get_expiring_batches(self, tenant: TenantContext, within_days: int = 30) -> list[dict[str, Any]]:
        cutoff = date.today() + timedelta(days=within_days)
        rows = self.db.scalars(
            select(StockBatch).where(
                StockBatch.organization_id == tenant.organization_id,
                StockBatch.expiry_date.is_not(None),
                StockBatch.expiry_date <= cutoff,
                StockBatch.is_deleted.is_(False),
            )
        ).all()
        return [
            {
                "batch_id": str(b.id),
                "item_id": str(b.item_id),
                "batch_number": b.batch_number,
                "expiry_date": str(b.expiry_date),
            }
            for b in rows
        ]
