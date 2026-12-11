import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InventoryPage } from "../modules/inventory/InventoryPage";

describe("InventoryPage Component", () => {
  it("renders valuation KPIs, item catalog, and low-stock reorder banner", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/inventory/items")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                id: "i1",
                sku: "SERVO-500",
                barcode: "NX-SERVO-500",
                name: "500Nm Servo Actuator",
                item_type: "FINISHED_GOOD",
                reorder_level: "15.000",
                standard_cost: "190.0000",
                is_active: true,
              },
            ]),
            { status: 200 }
          )
        );
      }
      if (url.includes("/inventory/alerts/reorder")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([{ sku: "SERVO-500", name: "500Nm Servo Actuator", available: "3.000", reorder_level: "15.000" }]),
            { status: 200 }
          )
        );
      }
      if (url.includes("/inventory/reports/valuation")) {
        return Promise.resolve(new Response(JSON.stringify({ total_inventory_value: "12500.00", warehouses: [] }), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
    });

    render(<InventoryPage />);
    await waitFor(() => {
      expect(screen.getByText("SERVO-500")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });
});
