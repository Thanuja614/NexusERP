"""Product & Service Catalog engine: variants, bundles, tiered pricing, discounts, availability, profitability."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.modules.inventory.models import StockLevel
from app.modules.products.models import (
    DiscountRule,
    PriceList,
    ProductBundleItem,
    ProductMaster,
    ProductVariant,
)
from app.modules.products.schemas import (
    BundleComponentInput,
    DiscountRuleCreate,
    PriceListCreate,
    ProductCreate,
    VariantCreate,
)


class ProductCatalogService:
    """Manages commercial catalog, variants, bundles, dynamic pricing, and product profitability."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_product(
        self, tenant: TenantContext, payload: ProductCreate, *, is_sample_data: bool = False
    ) -> ProductMaster:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(ProductMaster).where(
                ProductMaster.organization_id == tenant.organization_id,
                ProductMaster.code == code,
                ProductMaster.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Product '{code}' already exists.")
        prod = ProductMaster(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            catalog_type=payload.catalog_type,
            inventory_item_id=payload.inventory_item_id,
            lifecycle_stage=payload.lifecycle_stage,
            base_price=payload.base_price,
            cost_price=payload.cost_price,
            currency=payload.currency.upper(),
            tax_rate_percent=payload.tax_rate_percent,
            specifications_json=payload.specifications,
            description=payload.description,
            is_bundle=payload.is_bundle,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(prod)
        self.db.flush()
        return prod

    def add_variant(self, tenant: TenantContext, payload: VariantCreate) -> ProductVariant:
        prod = self.db.get(ProductMaster, payload.product_id)
        if prod is None or prod.is_deleted:
            raise ResourceNotFoundError("Product not found.")
        tenant.assert_same_organization(prod.organization_id)
        v = ProductVariant(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            product_id=prod.id,
            variant_sku=payload.variant_sku.strip().upper(),
            name=payload.name.strip(),
            attributes_json=payload.attributes,
            price_override=payload.price_override,
            inventory_item_id=payload.inventory_item_id,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(v)
        self.db.flush()
        return v

    def set_bundle_components(
        self, tenant: TenantContext, bundle_product_id: uuid.UUID, components: list[BundleComponentInput]
    ) -> list[ProductBundleItem]:
        bundle = self.db.get(ProductMaster, bundle_product_id)
        if bundle is None or bundle.is_deleted:
            raise ResourceNotFoundError("Bundle product not found.")
        tenant.assert_same_organization(bundle.organization_id)
        bundle.is_bundle = True
        for existing in list(
            self.db.scalars(
                select(ProductBundleItem).where(ProductBundleItem.bundle_product_id == bundle.id)
            ).all()
        ):
            self.db.delete(existing)
        self.db.flush()

        created = []
        for comp in components:
            if comp.component_product_id == bundle.id:
                raise BusinessRuleViolationError("Bundle cannot reference itself.")
            bi = ProductBundleItem(
                organization_id=tenant.organization_id,
                company_id=tenant.company_id,
                bundle_product_id=bundle.id,
                component_product_id=comp.component_product_id,
                quantity=comp.quantity,
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
            self.db.add(bi)
            created.append(bi)
        self.db.flush()
        return created

    def create_price_list(self, tenant: TenantContext, payload: PriceListCreate) -> PriceList:
        pl = PriceList(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            customer_segment=payload.customer_segment.upper(),
            currency=payload.currency.upper(),
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
            items_json=payload.items,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(pl)
        self.db.flush()
        return pl

    def create_discount_rule(self, tenant: TenantContext, payload: DiscountRuleCreate) -> DiscountRule:
        rule = DiscountRule(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            discount_type=payload.discount_type,
            value=payload.value,
            min_quantity=payload.min_quantity,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(rule)
        self.db.flush()
        return rule

    def quote_effective_price(
        self,
        tenant: TenantContext,
        product_id: uuid.UUID,
        quantity: int = 1,
        customer_segment: str = "STANDARD",
        promo_code: str | None = None,
    ) -> dict[str, Any]:
        """Resolve unit price from active price lists and apply eligible discount rules."""
        prod = self.db.get(ProductMaster, product_id)
        if prod is None or prod.is_deleted:
            raise ResourceNotFoundError("Product not found.")
        tenant.assert_same_organization(prod.organization_id)

        unit_price = Decimal(prod.base_price)
        today = date.today()
        pls = list(
            self.db.scalars(
                select(PriceList).where(
                    PriceList.organization_id == tenant.organization_id,
                    PriceList.customer_segment == customer_segment.upper(),
                    PriceList.valid_from <= today,
                    PriceList.is_deleted.is_(False),
                )
            ).all()
        )
        for pl in pls:
            if pl.valid_to and pl.valid_to < today:
                continue
            for entry in pl.items_json:
                if entry.get("product_id") == str(prod.id):
                    unit_price = Decimal(str(entry["unit_price"]))

        discount_amount = Decimal("0.00")
        if promo_code:
            rule = self.db.scalar(
                select(DiscountRule).where(
                    DiscountRule.organization_id == tenant.organization_id,
                    DiscountRule.code == promo_code.strip().upper(),
                    DiscountRule.is_active.is_(True),
                    DiscountRule.is_deleted.is_(False),
                )
            )
            if rule and quantity >= rule.min_quantity:
                if rule.discount_type == "PERCENT":
                    discount_amount = (unit_price * rule.value / Decimal("100")).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                else:
                    discount_amount = min(unit_price, Decimal(rule.value))

        final_unit = max(Decimal("0.00"), unit_price - discount_amount)
        return {
            "product_id": str(prod.id),
            "code": prod.code,
            "base_price": str(prod.base_price),
            "effective_unit_price": str(final_unit),
            "discount_per_unit": str(discount_amount),
            "quantity": quantity,
            "line_subtotal": str((final_unit * quantity).quantize(Decimal("0.01"))),
        }

    def check_availability_and_profitability(
        self, tenant: TenantContext, product_id: uuid.UUID
    ) -> dict[str, Any]:
        prod = self.db.get(ProductMaster, product_id)
        if prod is None or prod.is_deleted:
            raise ResourceNotFoundError("Product not found.")
        tenant.assert_same_organization(prod.organization_id)

        available_qty = Decimal("0.000")
        if prod.inventory_item_id:
            totals = self.db.execute(
                select(
                    func.coalesce(func.sum(StockLevel.quantity_on_hand - StockLevel.quantity_reserved), 0)
                ).where(
                    StockLevel.organization_id == tenant.organization_id,
                    StockLevel.item_id == prod.inventory_item_id,
                )
            ).scalar()
            available_qty = Decimal(str(totals or 0))
        elif prod.catalog_type == "SERVICE":
            available_qty = Decimal("999999.000")

        margin = prod.base_price - prod.cost_price
        margin_pct = float((margin / prod.base_price) * 100) if prod.base_price > 0 else 0.0
        return {
            "product_id": str(prod.id),
            "code": prod.code,
            "lifecycle_stage": prod.lifecycle_stage,
            "available_quantity": str(available_qty),
            "unit_price": str(prod.base_price),
            "unit_cost": str(prod.cost_price),
            "unit_margin": str(margin),
            "margin_percent": round(margin_pct, 2),
        }
