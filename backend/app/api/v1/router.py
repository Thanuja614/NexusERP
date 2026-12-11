"""Top-level v1 REST API router aggregating all domain routers."""

from fastapi import APIRouter

from app.modules.ai.router import router as ai_router
from app.modules.enterprise.router import router as enterprise_router
from app.modules.finance.router import router as finance_router
from app.modules.hrm.router import router as hrm_router
from app.modules.iam.router import router as iam_router
from app.modules.inventory.router import router as inventory_router
from app.modules.manufacturing.router import router as manufacturing_router
from app.modules.organization.fiscal_router import router as org_fiscal_router
from app.modules.organization.router import router as org_router
from app.modules.procurement.router import router as procurement_router
from app.modules.products.router import router as products_router
from app.modules.projects.service_router import router as projects_router
from app.modules.sales_crm.router import router as sales_crm_router
from app.modules.support.service_router import router as support_router
from app.modules.workflow.service_router import router as workflow_router

api_v1_router = APIRouter()
api_v1_router.include_router(iam_router)
api_v1_router.include_router(org_router)
api_v1_router.include_router(org_fiscal_router)
api_v1_router.include_router(hrm_router)
api_v1_router.include_router(finance_router)
api_v1_router.include_router(inventory_router)
api_v1_router.include_router(procurement_router)
api_v1_router.include_router(products_router)
api_v1_router.include_router(sales_crm_router)
api_v1_router.include_router(manufacturing_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(support_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(workflow_router)
api_v1_router.include_router(enterprise_router)
