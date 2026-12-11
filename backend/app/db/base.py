"""Central model metadata registry for Alembic and test schema provisioning."""

from app.db.mixins import Base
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

__all__ = ["Base"]
