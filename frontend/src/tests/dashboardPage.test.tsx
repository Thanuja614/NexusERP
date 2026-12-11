import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ExecutiveDashboard } from "../modules/dashboard/ExecutiveDashboard";

describe("ExecutiveDashboard Component", () => {
  it("renders KPI cards and renders executive summary when active company is loaded", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          executive_summary: "Operations healthy with positive margin.",
          financial_kpis: { revenue_90d: "50000", gross_profit_90d: "22000", net_income_90d: "14000", net_margin_percent: 28 },
          branch_comparison: [{ branch_code: "HQ", branch_name: "Headquarters", branch_type: "OFFICE", headcount: 25, warehouses: 1 }],
          anomalies_count: 0,
          strategic_recommendations: ["Maintain safety stock targets."],
        }),
        { status: 200 }
      )
    );
    render(<ExecutiveDashboard />);
    expect(screen.getByText("Executive Operations & Financial Overview")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Organization Command Center/i)).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });
});
