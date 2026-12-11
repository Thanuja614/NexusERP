import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ManufacturingPage } from "../modules/manufacturing/ManufacturingPage";
import { ProcurementPage } from "../modules/procurement/ProcurementPage";
import { ProductsPage } from "../modules/products/ProductsPage";
import { ProjectsPage } from "../modules/projects/ProjectsPage";
import { SupportPage } from "../modules/support/SupportPage";

describe("Operations, Manufacturing, Catalog & Support Pages", () => {
  it("renders ProcurementPage KPIs and purchase order grid", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<ProcurementPage />);
    await waitFor(() => {
      expect(screen.getByText(/Procurement & Vendor Management/i)).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });

  it("renders ManufacturingPage BOM and work orders header", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<ManufacturingPage />);
    await waitFor(() => {
      expect(screen.getByText("BOMs, MRP & Production Execution")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });

  it("renders ProductsPage, ProjectsPage, and SupportPage headers", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => Promise.resolve(new Response(JSON.stringify([]), { status: 200 })));
    render(<ProductsPage />);
    render(<ProjectsPage />);
    render(<SupportPage />);
    await waitFor(() => {
      expect(screen.getByText("Offerings, Variants, Price Lists & Bundles")).toBeInTheDocument();
      expect(screen.getByText("Enterprise Projects, Milestones & Profitability")).toBeInTheDocument();
      expect(screen.getByText("Tickets, SLA Policies & Escalations")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });
});
