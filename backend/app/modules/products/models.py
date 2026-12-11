"""Product & Service models: Catalog, Variants, Service Offerings, Price Lists, Bundles, Discounts."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import Base, EnterpriseEntityMixin


class ProductMaster(EnterpriseEntityMixin, Base):
    """Commercial product or service definition linked optionally to InventoryItem."""

    __tablename__ = "prd_products"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_prd_product_code"),)

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    catalog_type: Mapped[str] = mapped_column(String(24), default="PRODUCT", nullable=False)
    inventory_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    lifecycle_stage: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    tax_rate_percent: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=Decimal("0.0000"), nullable=False)
    specifications_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_bundle: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    variants: Mapped[list[ProductVariant]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class ProductVariant(EnterpriseEntityMixin, Base):
    """Attribute-driven SKU variant (e.g. size, voltage, color, license tier)."""

    __tablename__ = "prd_variants"
    __table_args__ = (UniqueConstraint("organization_id", "variant_sku", name="uq_prd_variant_sku"),)

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("prd_products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_sku: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    attributes_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    price_override: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    inventory_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    product: Mapped[ProductMaster] = relationship(back_populates="variants")


class ProductBundleItem(EnterpriseEntityMixin, Base):
    """Component line inside a commercial product bundle or kit."""

    __tablename__ = "prd_bundle_items"

    bundle_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("prd_products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    component_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("prd_products.id"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("1.000"), nullable=False)


class PriceList(EnterpriseEntityMixin, Base):
    """Customer-segment or region-specific price list."""

    __tablename__ = "prd_price_lists"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_prd_pricelist_code"),)

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_segment: Mapped[str] = mapped_column(String(48), default="STANDARD", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    items_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class DiscountRule(EnterpriseEntityMixin, Base):
    """Configurable percentage/fixed discount rule with quantity & promo code thresholds."""

    __tablename__ = "prd_discount_rules"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_prd_discount_code"),)

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    discount_type: Mapped[str] = mapped_column(String(16), default="PERCENT", nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    min_quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
