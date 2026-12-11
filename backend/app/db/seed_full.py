"""Full cross-module realistic enterprise sample dataset seeder (all records tagged is_sample_data=True)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.db.seed import seed_phase1_sample_enterprise
from app.modules.enterprise.models import FixedAsset, KnowledgeArticle, LogisticsShipment
from app.modules.finance.ap_ar_service import FinanceOperationsService
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.schemas import BankAccountCreate, JournalEntryCreate, JournalLineInput
from app.modules.hrm.schemas import (
    CompensationAssignRequest,
    DesignationCreate,
    EmployeeCreate,
    PayrollRunCreate,
    SalaryStructureCreate,
)
from app.modules.hrm.service import HRMService
from app.modules.iam.models import User
from app.modules.inventory.schemas import (
    CategoryCreate,
    InventoryItemCreate,
    StockAdjustmentRequest,
    WarehouseCreate,
)
from app.modules.inventory.service import InventoryService
from app.modules.manufacturing.schemas import (
    BOMComponentInput,
    BOMCreate,
    WorkCenterCreate,
    WorkOrderCreate,
)
from app.modules.manufacturing.service import ManufacturingService
from app.modules.organization.models import Branch, Company, Department, Organization
from app.modules.procurement.schemas import POLineInput, PurchaseOrderCreate, VendorCreate
from app.modules.procurement.service import ProcurementService
from app.modules.products.schemas import ProductCreate
from app.modules.products.service import ProductCatalogService
from app.modules.projects.service_router import ProjectCreate, ProjectService
from app.modules.sales_crm.schemas import (
    CustomerCreate,
    OpportunityCreate,
    SalesOrderCreate,
    SalesOrderLineInput,
)
from app.modules.sales_crm.service import SalesCRMService
from app.modules.support.service_router import SLAPolicyCreate, SupportService, TicketCreate
from app.modules.workflow.service_router import (
    WorkflowDefinitionCreate,
    WorkflowEngineService,
    WorkflowStepInput,
)


def seed_full_demo_enterprise(db: Session) -> dict[str, Any]:
    """Idempotently seed Meridian Global Holdings across all ERP modules (is_sample_data=True)."""
    base_res = seed_phase1_sample_enterprise(db)
    org = db.scalar(select(Organization).where(Organization.code == "MERIDIAN"))
    mna = db.scalar(select(Company).where(Company.organization_id == org.id, Company.code == "MNA"))
    plant = db.scalar(select(Branch).where(Branch.organization_id == org.id, Branch.code == "PLT-OH"))
    dept_prod = db.scalar(select(Department).where(Department.organization_id == org.id, Department.code == "PROD"))
    admin_user = db.scalar(select(User).where(User.organization_id == org.id, User.username == "meridian_admin"))

    tenant = TenantContext(
        organization_id=org.id,
        user_id=admin_user.id if admin_user else uuid.UUID(int=1),
        company_id=mna.id,
        branch_id=plant.id if plant else None,
        is_super_admin=True,
    )

    gl = GeneralLedgerService(db)
    accounts = gl.seed_standard_coa(tenant, mna.id, "USD", is_sample_data=True)
    if base_res["status"] == "already_seeded" and accounts.get("1000"):
        existing_je = db.scalar(
            select(FixedAsset).where(FixedAsset.organization_id == org.id, FixedAsset.asset_code == "AST-MILL-01")
        )
        if existing_je is not None:
            return {"status": "already_fully_seeded", "organization_id": str(org.id)}

    # Finance capital & bank
    fin_ops = FinanceOperationsService(db)
    fin_ops.create_bank_account(
        tenant,
        BankAccountCreate(
            company_id=mna.id,
            account_code="CHK-OPS",
            bank_name="JPMorgan Commercial",
            account_number_masked="****8891",
            gl_account_id=accounts["1000"].id,
            opening_balance=Decimal("250000.00"),
        ),
        is_sample_data=True,
    )
    gl.create_journal_entry(
        tenant,
        JournalEntryCreate(
            company_id=mna.id,
            entry_number="JE-SEED-OPEN",
            posting_date=date(date.today().year, 1, 1),
            source_module="EQUITY",
            description="Sample opening equity capitalization",
            auto_post=True,
            lines=[
                JournalLineInput(account_id=accounts["1000"].id, description="Opening Cash", debit=Decimal("250000.00")),
                JournalLineInput(account_id=accounts["3000"].id, description="Share Capital", credit=Decimal("250000.00")),
            ],
        ),
        is_sample_data=True,
    )

    # HRM sample staff & payroll
    hrm = HRMService(db)
    desig = hrm.create_designation(tenant, DesignationCreate(code="ENG-L4", title="Senior Systems Engineer", grade="L4"), is_sample_data=True)
    emp = hrm.create_employee(
        tenant,
        EmployeeCreate(
            employee_code="MNA-001",
            first_name="Liam",
            last_name="Kowalski",
            work_email="liam.k@meridian.example.com",
            company_id=mna.id,
            department_id=dept_prod.id if dept_prod else None,
            designation_id=desig.id,
            hire_date=date(date.today().year, 1, 5),
            hourly_cost_rate=Decimal("85.00"),
            skills=["Python", "Robotics", "PLC"],
        ),
        is_sample_data=True,
    )
    ss = hrm.create_salary_structure(tenant, SalaryStructureCreate(code="STD-US", name="US Salaried", components=[]), is_sample_data=True)
    hrm.assign_compensation(
        tenant,
        CompensationAssignRequest(
            employee_id=emp.id,
            salary_structure_id=ss.id,
            base_monthly_salary=Decimal("8500.00"),
            effective_from=date(date.today().year, 1, 1),
        ),
        is_sample_data=True,
    )
    run = hrm.generate_payroll_run(
        tenant,
        PayrollRunCreate(
            company_id=mna.id,
            run_code="PR-SEED-01",
            period_start=date(date.today().year, 1, 1),
            period_end=date(date.today().year, 1, 31),
        ),
        is_sample_data=True,
    )
    fin_ops.post_payroll_to_gl(tenant, run.id, date(date.today().year, 1, 31))

    # Inventory & Warehouse
    inv = InventoryService(db)
    wh = inv.create_warehouse(
        tenant,
        WarehouseCreate(company_id=mna.id, branch_id=plant.id if plant else None, code="WH-COL", name="Columbus Distribution Center", total_capacity_units=Decimal("10000")),
        is_sample_data=True,
    )
    cat = inv.create_category(tenant, CategoryCreate(code="IND-ACT", name="Industrial Actuators"), is_sample_data=True)
    raw_item = inv.create_item(
        tenant,
        InventoryItemCreate(category_id=cat.id, sku="RAW-AL-20", name="Aerospace Aluminum Housing", item_type="RAW_MATERIAL", standard_cost=Decimal("45.00")),
        is_sample_data=True,
    )
    fg_item = inv.create_item(
        tenant,
        InventoryItemCreate(category_id=cat.id, sku="ACT-SERVO-500", name="Nexus 500Nm Servo Actuator", item_type="FINISHED_GOOD", reorder_level=Decimal("15"), reorder_quantity=Decimal("50"), standard_cost=Decimal("190.00"), default_sale_price=Decimal("420.00")),
        is_sample_data=True,
    )
    inv.adjust_stock(tenant, StockAdjustmentRequest(item_id=raw_item.id, warehouse_id=wh.id, quantity_delta=Decimal("120"), unit_cost=Decimal("45.00"), movement_type="RECEIPT"), is_sample_data=True)
    inv.adjust_stock(tenant, StockAdjustmentRequest(item_id=fg_item.id, warehouse_id=wh.id, quantity_delta=Decimal("40"), unit_cost=Decimal("190.00"), movement_type="RECEIPT"), is_sample_data=True)

    # Procurement
    proc = ProcurementService(db)
    vendor = proc.create_vendor(tenant, VendorCreate(vendor_code="VND-TITAN", name="Titan Alloys & Forgings"), is_sample_data=True)
    po = proc.create_purchase_order(
        tenant,
        PurchaseOrderCreate(
            company_id=mna.id,
            po_number="PO-SEED-101",
            vendor_id=vendor.id,
            warehouse_id=wh.id,
            order_date=date.today() - timedelta(days=5),
            expected_delivery_date=date.today() + timedelta(days=5),
            lines=[POLineInput(item_id=raw_item.id, description="Aluminum Housings", ordered_quantity=Decimal("50"), unit_price=Decimal("44.00"))],
        ),
        is_sample_data=True,
    )
    proc.approve_purchase_order(tenant, po.id)

    # Products & Sales CRM
    prd = ProductCatalogService(db)
    prod = prd.create_product(
        tenant,
        ProductCreate(code="PRD-ACT-500", name="Nexus 500Nm Servo Actuator", inventory_item_id=fg_item.id, base_price=Decimal("420.00"), cost_price=Decimal("190.00")),
        is_sample_data=True,
    )
    crm = SalesCRMService(db)
    cust = crm.create_customer(tenant, CustomerCreate(customer_code="CUST-ORION", name="Orion Automation Systems", segment="ENTERPRISE", credit_limit=Decimal("150000.00")), is_sample_data=True)
    crm.create_opportunity(tenant, OpportunityCreate(opportunity_number="OPP-SEED-01", customer_id=cust.id, title="Q3 Actuator Fleet Expansion", stage="NEGOTIATION", probability_percent=75, expected_value=Decimal("42000.00"), expected_close_date=date.today() + timedelta(days=20)))
    so = crm.create_sales_order(
        tenant,
        SalesOrderCreate(
            company_id=mna.id,
            order_number="SO-SEED-201",
            customer_id=cust.id,
            warehouse_id=wh.id,
            order_date=date.today() - timedelta(days=2),
            requested_delivery_date=date.today() + timedelta(days=3),
            lines=[SalesOrderLineInput(product_id=prod.id, description="Nexus 500Nm Servo Actuator", quantity=Decimal("10"), unit_price=Decimal("420.00"))],
        ),
        is_sample_data=True,
    )
    crm.fulfill_and_invoice_order(tenant, so.id, date.today() - timedelta(days=1))

    # Manufacturing, Projects, Support, Workflow, Assets
    mfg = ManufacturingService(db)
    wc = mfg.create_work_center(tenant, WorkCenterCreate(code="WC-ASM-1", name="Precision Assembly Line 1"), is_sample_data=True)
    bom = mfg.create_bom(
        tenant,
        BOMCreate(bom_code="BOM-ACT-500", finished_item_id=fg_item.id, work_center_id=wc.id, components=[BOMComponentInput(component_item_id=raw_item.id, quantity_required=Decimal("2.0000"))]),
        is_sample_data=True,
    )
    mfg.create_work_order(tenant, WorkOrderCreate(company_id=mna.id, wo_number="WO-SEED-301", bom_id=bom.id, warehouse_id=wh.id, planned_quantity=Decimal("10"), scheduled_start=date.today(), scheduled_end=date.today() + timedelta(days=7)), is_sample_data=True)

    ProjectService(db).create_project(tenant, ProjectCreate(project_code="PRJ-ORION-01", name="Orion Plant Turnkey Deployment", customer_id=cust.id, start_date=date.today() - timedelta(days=15), end_date=date.today() + timedelta(days=75), budget_amount=Decimal("50000"), contract_value=Decimal("85000")), is_sample_data=True)
    sup = SupportService(db)
    sup.create_sla_policy(tenant, SLAPolicyCreate(code="SLA-MED", name="Standard Enterprise SLA", priority="MEDIUM"))
    sup.create_ticket(tenant, TicketCreate(ticket_number="TKT-SEED-01", customer_id=cust.id, priority="MEDIUM", subject="Calibration certificate inquiry"), is_sample_data=True)

    WorkflowEngineService(db).create_definition(
        tenant,
        WorkflowDefinitionCreate(
            code="WF-PO-THRESHOLD",
            name="PO Approval Above $5,000",
            module="PROCUREMENT",
            trigger_type="THRESHOLD",
            trigger_event="po.submitted",
            condition_json={"field": "amount", "op": "gt", "value": 5000},
            steps=[
                WorkflowStepInput(step_order=1, step_name="Supply Chain Manager", assigned_role="INVENTORY_MANAGER"),
                WorkflowStepInput(step_order=2, step_name="Finance Controller", assigned_role="FINANCE_CONTROLLER"),
            ],
        ),
        is_sample_data=True,
    )

    db.add(FixedAsset(organization_id=org.id, company_id=mna.id, asset_code="AST-MILL-01", name="Haas VF-4 CNC Mill", purchase_date=date(date.today().year, 1, 10), purchase_cost=Decimal("96000.00"), useful_life_months=96, is_sample_data=True))
    db.add(LogisticsShipment(organization_id=org.id, company_id=mna.id, tracking_number="TRK-SEED-778", carrier_name="FedEx Freight", sales_order_id=so.id, destination_address="Detroit Plant #4", freight_cost=Decimal("320.00"), is_sample_data=True))
    db.add(KnowledgeArticle(organization_id=org.id, company_id=mna.id, slug="sop-three-way-match", category="FINANCE", title="Three-Way PO/GRN/Invoice Matching Policy", body="All vendor bills above $1,000 require matching GRN verification before AP payment.", is_sample_data=True))
    db.flush()

    return {"status": "fully_seeded", "organization_id": str(org.id), "company_id": str(mna.id)}
