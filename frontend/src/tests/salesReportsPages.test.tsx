import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ReportsPage } from "../modules/reports/ReportsSettingsPage";
import { SalesPage } from "../modules/sales/SalesPage";

describe("SalesPage & Enterprise ReportsPage", () => {
  it("renders SalesPage KPI metrics and order-to-cash header", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<SalesPage />);
    await waitFor(() => {
      expect(screen.getByText("Pipeline, Quotations & Order-to-Cash")).toBeInTheDocument();
      expect(screen.getByText("Open Opportunities")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });

  it("renders ReportsPage dataset explorer and backup snapshot card", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<ReportsPage />);
    await waitFor(() => {
      expect(screen.getByText("Report Designer, Export Center & Backups")).toBeInTheDocument();
      expect(screen.getByText("Dynamic Dataset Explorer")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });
});
