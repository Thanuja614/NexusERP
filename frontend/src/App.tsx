import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { useAuthStore } from "./app/authStore";
import { AppShell } from "./components/AppShell";
import { LoginPage } from "./modules/auth/LoginPage";

const ExecutiveDashboard = lazy(() =>
  import("./modules/dashboard/ExecutiveDashboard").then((m) => ({ default: m.ExecutiveDashboard }))
);
const OrganizationPage = lazy(() =>
  import("./modules/org/OrganizationPage").then((m) => ({ default: m.OrganizationPage }))
);
const IAMPage = lazy(() => import("./modules/iam/IAMPage").then((m) => ({ default: m.IAMPage })));
const HRMPage = lazy(() => import("./modules/hrm/HRMPage").then((m) => ({ default: m.HRMPage })));
const FinancePage = lazy(() =>
  import("./modules/finance/FinancePage").then((m) => ({ default: m.FinancePage }))
);
const InventoryPage = lazy(() =>
  import("./modules/inventory/InventoryPage").then((m) => ({ default: m.InventoryPage }))
);
const ProcurementPage = lazy(() =>
  import("./modules/procurement/ProcurementPage").then((m) => ({ default: m.ProcurementPage }))
);
const ProductsPage = lazy(() =>
  import("./modules/products/ProductsPage").then((m) => ({ default: m.ProductsPage }))
);
const SalesPage = lazy(() =>
  import("./modules/sales/SalesPage").then((m) => ({ default: m.SalesPage }))
);
const ManufacturingPage = lazy(() =>
  import("./modules/manufacturing/ManufacturingPage").then((m) => ({ default: m.ManufacturingPage }))
);
const ProjectsPage = lazy(() =>
  import("./modules/projects/ProjectsPage").then((m) => ({ default: m.ProjectsPage }))
);
const SupportPage = lazy(() =>
  import("./modules/support/SupportPage").then((m) => ({ default: m.SupportPage }))
);
const AIDecisionPage = lazy(() =>
  import("./modules/ai/AIDecisionPage").then((m) => ({ default: m.AIDecisionPage }))
);
const WorkflowPage = lazy(() =>
  import("./modules/workflow/WorkflowPage").then((m) => ({ default: m.WorkflowPage }))
);
const EnterprisePage = lazy(() =>
  import("./modules/enterprise/EnterprisePage").then((m) => ({ default: m.EnterprisePage }))
);
const ReportsPage = lazy(() =>
  import("./modules/reports/ReportsSettingsPage").then((m) => ({ default: m.ReportsPage }))
);
const SettingsPage = lazy(() =>
  import("./modules/reports/ReportsSettingsPage").then((m) => ({ default: m.SettingsPage }))
);

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
};

const PageLoader: React.FC = () => (
  <div className="p-6 text-xs text-slate-500">Loading module workspace...</div>
);

export const App: React.FC = () => (
  <BrowserRouter>
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <AppShell />
            </ProtectedRoute>
          }
        >
          <Route index element={<ExecutiveDashboard />} />
          <Route path="organization" element={<OrganizationPage />} />
          <Route path="iam" element={<IAMPage />} />
          <Route path="hrm" element={<HRMPage />} />
          <Route path="finance" element={<FinancePage />} />
          <Route path="inventory" element={<InventoryPage />} />
          <Route path="procurement" element={<ProcurementPage />} />
          <Route path="products" element={<ProductsPage />} />
          <Route path="sales" element={<SalesPage />} />
          <Route path="manufacturing" element={<ManufacturingPage />} />
          <Route path="projects" element={<ProjectsPage />} />
          <Route path="support" element={<SupportPage />} />
          <Route path="ai" element={<AIDecisionPage />} />
          <Route path="workflows" element={<WorkflowPage />} />
          <Route path="enterprise" element={<EnterprisePage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  </BrowserRouter>
);

export default App;
