"""Central model metadata registry for Alembic and test schema provisioning."""

from app.db.mixins import Base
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
