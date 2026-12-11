import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EnterprisePage } from "../modules/enterprise/EnterprisePage";
import { IAMPage } from "../modules/iam/IAMPage";
import { OrganizationPage } from "../modules/org/OrganizationPage";

describe("Organization, IAM & Enterprise Suite Pages", () => {
  it("renders OrganizationPage hierarchy tabs and register button", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<OrganizationPage />);
    await waitFor(() => {
      expect(screen.getByText("Corporate Structure & Fiscal Calendar")).toBeInTheDocument();
      expect(screen.getByText("Register Subsidiary")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });

  it("renders IAMPage users, RBAC roles, and security audit trail tabs", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<IAMPage />);
    await waitFor(() => {
      expect(screen.getByText("Users, RBAC Roles & Security Audit Trails")).toBeInTheDocument();
      expect(screen.getByText("Security Audit Trail")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });

  it("renders EnterprisePage asset book value and compliance registers", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<EnterprisePage />);
    await waitFor(() => {
      expect(screen.getByText("Assets, Fleet, Logistics, Compliance & Risk")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });
});
