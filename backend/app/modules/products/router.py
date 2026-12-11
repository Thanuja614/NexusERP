"""Product & Service Catalog REST API endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import require_permissions
from app.modules.products.models import DiscountRule, PriceList, ProductMaster, ProductVariant
from app.modules.products.schemas import (
    BundleComponentInput,
    DiscountRuleCreate,
    PriceListCreate,
    ProductCreate,
    ProductResponse,
    VariantCreate,
)
from app.modules.products.service import ProductCatalogService

router = APIRouter(prefix="/products", tags=["Product & Service Catalog"])


@router.get("", response_model=list[ProductResponse])
def list_products(
    catalog_type: str | None = None,
    tenant: TenantContext = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> list[ProductResponse]:
    stmt = select(ProductMaster).where(
        ProductMaster.organization_id == tenant.organization_id, ProductMaster.is_deleted.is_(False)
    )
    if catalog_type:
        stmt = stmt.where(ProductMaster.catalog_type == catalog_type.upper())
    rows = db.scalars(stmt.order_by(ProductMaster.code)).all()
    return [ProductResponse.model_validate(r) for r in rows]


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    tenant: TenantContext = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return ProductResponse.model_validate(ProductCatalogService(db).create_product(tenant, payload))


@router.post("/variants", status_code=status.HTTP_201_CREATED)
def add_variant(
    payload: VariantCreate,
    tenant: TenantContext = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    v = ProductCatalogService(db).add_variant(tenant, payload)
    return {"id": str(v.id), "variant_sku": v.variant_sku, "name": v.name}


@router.get("/{product_id}/variants")
def list_variants(
    product_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ProductVariant).where(
            ProductVariant.organization_id == tenant.organization_id,
            ProductVariant.product_id == product_id,
            ProductVariant.is_deleted.is_(False),
        )
    ).all()
    return [{"id": str(v.id), "variant_sku": v.variant_sku, "name": v.name, "attributes": v.attributes_json} for v in rows]


@router.put("/{product_id}/bundle")
def set_bundle_components(
    product_id: uuid.UUID,
    components: list[BundleComponentInput],
    tenant: TenantContext = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items = ProductCatalogService(db).set_bundle_components(tenant, product_id, components)
    return {"bundle_product_id": str(product_id), "component_count": len(items)}


@router.post("/price-lists", status_code=status.HTTP_201_CREATED)
def create_price_list(
    payload: PriceListCreate,
    tenant: TenantContext = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pl = ProductCatalogService(db).create_price_list(tenant, payload)
    return {"id": str(pl.id), "code": pl.code, "customer_segment": pl.customer_segment}


@router.get("/price-lists")
def list_price_lists(
    tenant: TenantContext = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(PriceList).where(PriceList.organization_id == tenant.organization_id, PriceList.is_deleted.is_(False))
    ).all()
    return [{"id": str(r.id), "code": r.code, "name": r.name, "customer_segment": r.customer_segment} for r in rows]


@router.post("/discounts", status_code=status.HTTP_201_CREATED)
def create_discount(
    payload: DiscountRuleCreate,
    tenant: TenantContext = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    d = ProductCatalogService(db).create_discount_rule(tenant, payload)
    return {"id": str(d.id), "code": d.code, "discount_type": d.discount_type, "value": str(d.value)}


@router.get("/discounts")
def list_discounts(
    tenant: TenantContext = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(DiscountRule).where(DiscountRule.organization_id == tenant.organization_id, DiscountRule.is_deleted.is_(False))
    ).all()
    return [{"id": str(r.id), "code": r.code, "name": r.name, "discount_type": r.discount_type, "value": str(r.value)} for r in rows]


@router.get("/{product_id}/quote-price")
def quote_effective_price(
    product_id: uuid.UUID,
    quantity: int = Query(default=1, ge=1),
    customer_segment: str = Query(default="STANDARD"),
    promo_code: str | None = None,
    tenant: TenantContext = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ProductCatalogService(db).quote_effective_price(
        tenant, product_id, quantity=quantity, customer_segment=customer_segment, promo_code=promo_code
    )


@router.get("/{product_id}/availability")
def get_availability_and_profitability(
    product_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ProductCatalogService(db).check_availability_and_profitability(tenant, product_id)
