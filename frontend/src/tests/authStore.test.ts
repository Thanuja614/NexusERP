import { beforeEach, describe, expect, it } from "vitest";
import { useAuthStore } from "../app/authStore";

describe("useAuthStore RBAC & Company Switching", () => {
  beforeEach(() => {
    useAuthStore.getState().logout();
  });

  it("tracks session, company switch, and permission checks", () => {
    const store = useAuthStore.getState();
    store.setSession(
      {
        access_token: "acc-123",
        refresh_token: "ref-456",
        token_type: "bearer",
        expires_at: "2027-01-01T00:00:00Z",
        user_id: "u1",
        organization_id: "o1",
        company_id: "c1",
        roles: ["FINANCE_CONTROLLER"],
        permissions: ["finance.coa:read", "finance.journal:post"],
      },
      "MERIDIAN"
    );

    const state = useAuthStore.getState();
    expect(state.isAuthenticated).toBe(true);
    expect(state.organizationCode).toBe("MERIDIAN");
    expect(state.hasPermission("finance.journal:post")).toBe(true);
    expect(state.hasPermission("hrm.payroll:run")).toBe(false);

    state.setActiveCompanyId("c2");
    expect(useAuthStore.getState().activeCompanyId).toBe("c2");
  });
});
