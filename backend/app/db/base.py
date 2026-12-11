"""Central model metadata registry for Alembic and test schema provisioning."""

from app.db.mixins import Base
from app.modules.ai.models import (  # noqa: F401
    AIAnomalyAlert,
    AIInsightLog,
    AIPredictionRecord,
)
from app.modules.enterprise.models import (  # noqa: F401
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
from app.modules.finance.models import (  # noqa: F401
    Account,
    BankAccount,
    BankStatementLine,
    BudgetAllocation,
    ExpenseClaim,
    FinancialInvoice,
    IncomeRecord,
    JournalEntry,
    JournalEntryLine,
    PaymentRecord,
    TaxCode,
)
from app.modules.hrm.models import (  # noqa: F401
    AttendanceRecord,
    Designation,
    Employee,
    EmployeeCompensation,
    EmployeeDocument,
    JobApplicant,
    JobRequisition,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    OnboardingTask,
    PayrollRun,
    Payslip,
    PerformanceReview,
    SalaryStructure,
    ShiftAssignment,
    ShiftTemplate,
    TrainingEnrollment,
    TrainingProgram,
)
from app.modules.iam.models import (  # noqa: F401
    Permission,
    Role,
    RolePermission,
    SecurityAuditLog,
    User,
    UserRole,
    UserSession,
)
from app.modules.inventory.models import (  # noqa: F401
    InventoryItem,
    InventoryReconciliation,
    ProductCategory,
    SerialNumber,
    StockBatch,
    StockLevel,
    StockMovement,
    StockTransfer,
    Warehouse,
    WarehouseZone,
)
from app.modules.manufacturing.models import (  # noqa: F401
    BillOfMaterials,
    BOMComponent,
    QualityInspection,
    WorkCenter,
    WorkOrder,
)
from app.modules.organization.models import (  # noqa: F401
    AccountingPeriod,
    Branch,
    BusinessUnit,
    Company,
    CurrencyRate,
    Department,
    EnterpriseConfigEntry,
    FiscalYear,
    Organization,
)
from app.modules.procurement.models import (  # noqa: F401
    GoodsReceiptNote,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    RequestForQuotation,
    Vendor,
    VendorContract,
    VendorQuotation,
)
from app.modules.products.models import (  # noqa: F401
    DiscountRule,
    PriceList,
    ProductBundleItem,
    ProductMaster,
    ProductVariant,
)
from app.modules.projects.models import (  # noqa: F401
    Project,
    ProjectAllocation,
    ProjectExpense,
    ProjectMilestone,
    ProjectTask,
)
from app.modules.sales_crm.models import (  # noqa: F401
    Customer,
    CustomerCommunication,
    Opportunity,
    SalesLead,
    SalesOrder,
    SalesOrderLine,
    SalesQuotation,
    SalesTarget,
)
from app.modules.support.models import (  # noqa: F401
    SLAPolicy,
    SupportTicket,
    TicketComment,
)
from app.modules.workflow.models import (  # noqa: F401
    WorkflowApprovalTask,
    WorkflowAuditLog,
    WorkflowDefinition,
    WorkflowInstance,
)

__all__ = ["Base"]
