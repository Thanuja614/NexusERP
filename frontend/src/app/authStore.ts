import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Company, TokenPair, UserProfile } from "../types/erp";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  organizationId: string | null;
  organizationCode: string | null;
  activeCompanyId: string | null;
  companies: Company[];
  user: UserProfile | null;
  roles: string[];
  permissions: string[];
  isAuthenticated: boolean;
  setSession: (tokens: TokenPair, orgCode: string) => void;
  setUser: (user: UserProfile) => void;
  setCompanies: (companies: Company[]) => void;
  setActiveCompanyId: (companyId: string) => void;
  hasPermission: (perm: string) => boolean;
  refreshTokens: () => Promise<boolean>;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      accessToken: null,
      refreshToken: null,
      organizationId: null,
      organizationCode: null,
      activeCompanyId: null,
      companies: [],
      user: null,
      roles: [],
      permissions: [],
      isAuthenticated: false,

      setSession: (tokens, orgCode) =>
        set({
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
          organizationId: tokens.organization_id,
          organizationCode: orgCode,
          activeCompanyId: tokens.company_id ?? get().activeCompanyId,
          roles: tokens.roles,
          permissions: tokens.permissions,
          isAuthenticated: true,
        }),

      setUser: (user) => set({ user }),

      setCompanies: (companies) =>
        set((state) => ({
          companies,
          activeCompanyId:
            state.activeCompanyId && companies.some((c) => c.id === state.activeCompanyId)
              ? state.activeCompanyId
              : companies[0]?.id ?? null,
        })),

      setActiveCompanyId: (companyId) => set({ activeCompanyId: companyId }),

      hasPermission: (perm) => {
        const { roles, permissions, user } = get();
        if (user?.is_super_admin || roles.includes("ORG_ADMIN")) return true;
        return permissions.includes(perm);
      },

      refreshTokens: async () => {
        const currentRefresh = get().refreshToken;
        if (!currentRefresh) return false;
        try {
          const res = await fetch("/api/v1/iam/auth/refresh", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ refresh_token: currentRefresh }),
          });
          if (!res.ok) return false;
          const next = (await res.json()) as TokenPair;
          set({
            accessToken: next.access_token,
            refreshToken: next.refresh_token,
            roles: next.roles,
            permissions: next.permissions,
            isAuthenticated: true,
          });
          return true;
        } catch {
          return false;
        }
      },

      logout: () =>
        set({
          accessToken: null,
          refreshToken: null,
          organizationId: null,
          organizationCode: null,
          activeCompanyId: null,
          companies: [],
          user: null,
          roles: [],
          permissions: [],
          isAuthenticated: false,
        }),
    }),
    {
      name: "nexuserp-auth-storage",
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        organizationId: state.organizationId,
        organizationCode: state.organizationCode,
        activeCompanyId: state.activeCompanyId,
        roles: state.roles,
        permissions: state.permissions,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
