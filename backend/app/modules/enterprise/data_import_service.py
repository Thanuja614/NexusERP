"""Bulk CSV dry-run validation and transactional import service for Customers and Inventory SKUs."""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleViolationError
from app.core.tenancy import TenantContext
from app.modules.inventory.models import InventoryItem
from app.modules.sales_crm.models import Customer

_ALLOWED_ITEM_TYPES = {"RAW_MATERIAL", "WORK_IN_PROGRESS", "FINISHED_GOOD", "CONSUMABLE"}


class EnterpriseDataImportService:
    """Validates and imports external CSV master data with strict tenant scoping and dry-run support."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def import_customers_csv(
        self,
        tenant: TenantContext,
        csv_content: str,
        *,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Parse and validate a Customer CSV payload; persist valid rows unless dry_run is True."""
        reader = self._open_csv(csv_content, required_columns={"customer_code", "name"})
        existing_codes = set(
            self.db.scalars(
                select(Customer.customer_code).where(
                    Customer.organization_id == tenant.organization_id,
                    Customer.is_deleted.is_(False),
                )
            ).all()
        )
        seen_in_batch: set[str] = set()
        errors: list[dict[str, Any]] = []
        valid_rows: list[dict[str, Any]] = []

        for line_no, raw in enumerate(reader, start=2):
            code = (raw.get("customer_code") or "").strip().upper()
            name = (raw.get("name") or "").strip()
            if not code or not name:
                errors.append({"line": line_no, "code": code, "error": "customer_code and name are required."})
                continue
            if code in existing_codes or code in seen_in_batch:
                errors.append({"line": line_no, "code": code, "error": f"Duplicate customer_code '{code}'."})
                continue

            credit_limit = self._parse_decimal(raw.get("credit_limit") or "50000.00", "credit_limit", errors, line_no, code)
            if credit_limit is None or credit_limit < 0:
                if credit_limit is not None:
                    errors.append({"line": line_no, "code": code, "error": "credit_limit cannot be negative."})
                continue

            terms_raw = (raw.get("payment_terms_days") or "30").strip()
            try:
                payment_terms = int(terms_raw)
                if payment_terms < 0:
                    raise ValueError("negative")
            except ValueError:
                errors.append({"line": line_no, "code": code, "error": "Invalid payment_terms_days."})
                continue

            seen_in_batch.add(code)
            valid_rows.append(
                {
                    "customer_code": code,
                    "name": name,
                    "segment": ((raw.get("segment") or "STANDARD").strip().upper())[:48],
                    "email": (raw.get("email") or "").strip() or None,
                    "phone": (raw.get("phone") or "").strip() or None,
                    "currency": ((raw.get("currency") or "USD").strip().upper())[:3],
                    "credit_limit": credit_limit,
                    "payment_terms_days": payment_terms,
                }
            )

        inserted = 0
        if not dry_run and valid_rows:
            for item in valid_rows:
                self.db.add(
                    Customer(
                        organization_id=tenant.organization_id,
                        company_id=tenant.company_id,
                        created_by=tenant.user_id,
                        updated_by=tenant.user_id,
                        **item,
                    )
                )
            self.db.flush()
            inserted = len(valid_rows)

        return {
            "entity": "CUSTOMERS",
            "dry_run": dry_run,
            "total_rows": len(valid_rows) + len(errors),
            "valid_count": len(valid_rows),
            "error_count": len(errors),
            "inserted_count": inserted,
            "errors": errors,
        }

    def import_inventory_items_csv(
        self,
        tenant: TenantContext,
        csv_content: str,
        *,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Parse and validate an InventoryItem CSV payload; persist valid rows unless dry_run is True."""
        reader = self._open_csv(csv_content, required_columns={"sku", "name"})
        existing_skus = set(
            self.db.scalars(
                select(InventoryItem.sku).where(
                    InventoryItem.organization_id == tenant.organization_id,
                    InventoryItem.is_deleted.is_(False),
                )
            ).all()
        )
        seen_skus: set[str] = set()
        errors: list[dict[str, Any]] = []
        valid_rows: list[dict[str, Any]] = []

        for line_no, raw in enumerate(reader, start=2):
            sku = (raw.get("sku") or "").strip().upper()
            name = (raw.get("name") or "").strip()
            item_type = (raw.get("item_type") or "FINISHED_GOOD").strip().upper()
            if not sku or not name:
                errors.append({"line": line_no, "code": sku, "error": "sku and name are required."})
                continue
            if item_type not in _ALLOWED_ITEM_TYPES:
                errors.append({"line": line_no, "code": sku, "error": f"Invalid item_type '{item_type}'."})
                continue
            if sku in existing_skus or sku in seen_skus:
                errors.append({"line": line_no, "code": sku, "error": f"Duplicate sku '{sku}'."})
                continue

            std_cost = self._parse_decimal(raw.get("standard_cost") or "0.00", "standard_cost", errors, line_no, sku)
            sale_price = self._parse_decimal(raw.get("default_sale_price") or "0.00", "default_sale_price", errors, line_no, sku)
            reorder_lvl = self._parse_decimal(raw.get("reorder_level") or "10.000", "reorder_level", errors, line_no, sku)
            if std_cost is None or sale_price is None or reorder_lvl is None:
                continue
            if std_cost < 0 or sale_price < 0 or reorder_lvl < 0:
                errors.append({"line": line_no, "code": sku, "error": "Cost, price, and reorder_level must be >= 0."})
                continue

            seen_skus.add(sku)
            valid_rows.append(
                {
                    "sku": sku,
                    "name": name,
                    "item_type": item_type,
                    "uom": ((raw.get("uom") or "EACH").strip().upper())[:24],
                    "standard_cost": std_cost,
                    "default_sale_price": sale_price,
                    "reorder_level": reorder_lvl,
                }
            )

        inserted = 0
        if not dry_run and valid_rows:
            for item in valid_rows:
                self.db.add(
                    InventoryItem(
                        organization_id=tenant.organization_id,
                        company_id=tenant.company_id,
                        created_by=tenant.user_id,
                        updated_by=tenant.user_id,
                        **item,
                    )
                )
            self.db.flush()
            inserted = len(valid_rows)

        return {
            "entity": "INVENTORY_ITEMS",
            "dry_run": dry_run,
            "total_rows": len(valid_rows) + len(errors),
            "valid_count": len(valid_rows),
            "error_count": len(errors),
            "inserted_count": inserted,
            "errors": errors,
        }

    def _open_csv(self, csv_content: str, *, required_columns: set[str]) -> csv.DictReader[str]:
        if not csv_content.strip():
            raise BusinessRuleViolationError("CSV content cannot be empty.")
        reader = csv.DictReader(io.StringIO(csv_content.strip()))
        fieldnames = {f.strip() for f in (reader.fieldnames or []) if f}
        missing = required_columns - fieldnames
        if missing:
            raise BusinessRuleViolationError(f"Missing required CSV columns: {sorted(missing)}")
        return reader

    def _parse_decimal(
        self,
        value: str,
        field_name: str,
        errors: list[dict[str, Any]],
        line_no: int,
        code: str,
    ) -> Decimal | None:
        try:
            return Decimal(value.strip())
        except (InvalidOperation, ValueError):
            errors.append({"line": line_no, "code": code, "error": f"Invalid decimal for {field_name}."})
            return None
