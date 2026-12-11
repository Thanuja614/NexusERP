import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Bot,
  Briefcase,
  Building2,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  DollarSign,
  Factory,
  FolderKanban,
  GitBranch,
  Headphones,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Settings,
  ShieldCheck,
  ShoppingCart,
  TrendingUp,
  Users,
} from "lucide-react";
import { useAuthStore } from "../app/authStore";
import { api } from "../services/apiClient";
import type { Company, UserProfile } from "../types/erp";

interface NavItem {
  to: string;
  label: string;
  icon: React.FC<{ className?: string }>;
  group: string;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Executive Overview", icon: LayoutDashboard, group: "Workspace" },
  { to: "/organization", label: "Organization & Companies", icon: Building2, group: "Core Setup" },
  { to: "/iam", label: "Users, Roles & Audit", icon: ShieldCheck, group: "Core Setup" },
  { to: "/hrm", label: "HR & Payroll", icon: Users, group: "Operations" },
  { to: "/finance", label: "Finance & Ledger", icon: DollarSign, group: "Operations" },
  { to: "/inventory", label: "Inventory & Warehouse", icon: Package, group: "Supply Chain" },
  { to: "/procurement", label: "Procurement & Vendors", icon: ShoppingCart, group: "Supply Chain" },
  { to: "/products", label: "Products & Pricing", icon: Briefcase, group: "Commercial" },
  { to: "/sales", label: "Sales & CRM", icon: TrendingUp, group: "Commercial" },
  { to: "/manufacturing", label: "Manufacturing & QC", icon: Factory, group: "Execution" },
  { to: "/projects", label: "Projects & Tasks", icon: FolderKanban, group: "Execution" },
  { to: "/support", label: "Support & SLA Desk", icon: Headphones, group: "Execution" },
  { to: "/ai", label: "AI Decision Intelligence", icon: Bot, group: "Intelligence" },
  { to: "/workflows", label: "Workflow Automation", icon: GitBranch, group: "Enterprise" },
  { to: "/enterprise", label: "Assets, Fleet & Compliance", icon: Cpu, group: "Enterprise" },
  { to: "/reports", label: "Reports & Data Hub", icon: Database, group: "Enterprise" },
  { to: "/settings", label: "Profile & Settings", icon: Settings, group: "Account" },
];

export const AppShell: React.FC = () => {
  const navigate = useNavigate();
  const {
    user,
    companies,
    activeCompanyId,
    organizationCode,
    setUser,
    setCompanies,
    setActiveCompanyId,
    logout,
  } = useAuthStore();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<
    Array<{ id: string; title: string; message: string; severity: string; is_read: boolean }>
  >([]);

  useEffect(() => {
    void (async () => {
      try {
        const [me, compList, notifs] = await Promise.all([
          api.get<UserProfile>("/iam/auth/me"),
          api.get<Company[]>("/organizations/companies"),
          api.get<Array<{ id: string; title: string; message: string; severity: string; is_read: boolean }>>(
            "/enterprise/notifications"
          ).catch(() => []),
        ]);
        setUser(me);
        setCompanies(compList);
        setNotifications(notifs);
      } catch {
        // Handled by apiClient refresh/logout
      }
    })();
  }, [setUser, setCompanies]);

  const unreadCount = notifications.filter((n) => !n.is_read).length;
  const groups = Array.from(new Set(NAV_ITEMS.map((i) => i.group)));

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-enterprise-900 text-slate-200">
      <div className="flex h-14 items-center justify-between border-b border-slate-800 px-3.5">
        {!collapsed && (
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded bg-enterprise-500 text-xs font-bold text-white">
              NX
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-white">NexusERP</div>
              <div className="text-[10px] uppercase tracking-wider text-slate-400">
                {organizationCode ?? "ENTERPRISE"}
              </div>
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          aria-label="Toggle sidebar"
          className="hidden rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:block"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <nav className="flex-1 space-y-4 overflow-y-auto px-2 py-3">
        {groups.map((grp) => (
          <div key={grp}>
            {!collapsed && (
              <div className="mb-1 px-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                {grp}
              </div>
            )}
            <div className="space-y-0.5">
              {NAV_ITEMS.filter((i) => i.group === grp).map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded px-2.5 py-1.5 text-xs font-medium transition-colors ${
                        isActive
                          ? "bg-enterprise-600 text-white"
                          : "text-slate-300 hover:bg-slate-800 hover:text-white"
                      }`
                    }
                    title={item.label}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-slate-800 p-2.5">
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800 hover:text-white"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {!collapsed && <span>Sign Out</span>}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className={`hidden shrink-0 transition-all lg:block ${collapsed ? "w-14" : "w-60"}`}>
        {sidebarContent}
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-60 shrink-0">{sidebarContent}</div>
          <div className="flex-1 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="rounded p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-slate-500">Active Company:</span>
              <select
                aria-label="Active Company Switcher"
                value={activeCompanyId ?? ""}
                onChange={(e) => setActiveCompanyId(e.target.value)}
                className="rounded border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-800"
              >
                {companies.length === 0 ? (
                  <option value="">Default Company</option>
                ) : (
                  companies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.code} — {c.name} ({c.base_currency})
                    </option>
                  ))
                )}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] text-slate-600 sm:inline-flex">
              <Activity className="h-3 w-3 text-emerald-600" /> System Online
            </span>

            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                aria-label="Notification Center"
                className="relative rounded p-1.5 text-slate-600 hover:bg-slate-100"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-rose-600 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 z-40 mt-2 w-80 rounded-md border border-slate-200 bg-white shadow-lg">
                  <div className="border-b border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700">
                    Notification Center ({notifications.length})
                  </div>
                  <div className="max-h-64 divide-y divide-slate-100 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <div className="px-3.5 py-4 text-center text-xs text-slate-500">
                        No recent workflow or alert notifications.
                      </div>
                    ) : (
                      notifications.map((n) => (
                        <div key={n.id} className="px-3.5 py-2.5 text-xs">
                          <div className="font-medium text-slate-800">{n.title}</div>
                          <div className="mt-0.5 text-slate-500">{n.message}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={() => navigate("/settings")}
              className="flex items-center gap-2 rounded border border-slate-200 px-2.5 py-1 text-left hover:bg-slate-50"
            >
              <div className="flex h-6 w-6 items-center justify-center rounded-full bg-enterprise-100 text-xs font-semibold text-enterprise-700">
                {(user?.full_name ?? "U")[0]}
              </div>
              <div className="hidden text-xs sm:block">
                <div className="font-medium text-slate-800">{user?.full_name ?? "Enterprise User"}</div>
                <div className="text-[10px] text-slate-500">{user?.roles?.[0] ?? "MEMBER"}</div>
              </div>
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-5">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
