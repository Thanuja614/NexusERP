import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { useAuthStore } from "./app/authStore";
import { AppShell } from "./components/AppShell";
import { AIDecisionPage } from "./modules/ai/AIDecisionPage";
import { LoginPage } from "./modules/auth/LoginPage";
import { ExecutiveDashboard } from "./modules/dashboard/ExecutiveDashboard";
import { EnterprisePage } from "./modules/enterprise/EnterprisePage";
import { FinancePage } from "./modules/finance/FinancePage";
import { HRMPage } from "./modules/hrm/HRMPage";
import { IAMPage } from "./modules/iam/IAMPage";
import { InventoryPage } from "./modules/inventory/InventoryPage";
import { ManufacturingPage } from "./modules/manufacturing/ManufacturingPage";
import { OrganizationPage } from "./modules/org/OrganizationPage";
import { ProcurementPage } from "./modules/procurement/ProcurementPage";
import { ProductsPage } from "./modules/products/ProductsPage";
import { ProjectsPage } from "./modules/projects/ProjectsPage";
import { ReportsPage, SettingsPage } from "./modules/reports/ReportsSettingsPage";
import { SalesPage } from "./modules/sales/SalesPage";
import { SupportPage } from "./modules/support/SupportPage";
import { WorkflowPage } from "./modules/workflow/WorkflowPage";

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
};

export const App: React.FC = () => (
  <BrowserRouter>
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
  </BrowserRouter>
);

export default App;
