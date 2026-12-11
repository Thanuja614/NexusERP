import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DynamicCustomFields } from "../components/DynamicCustomFields";
import { RecordDrawer } from "../components/RecordDrawer";
import { FinancePage } from "../modules/finance/FinancePage";

describe("FinancePage & Enterprise UI Widgets", () => {
  it("opens RecordDrawer and closes on button click", () => {
    const onClose = vi.fn();
    render(
      <RecordDrawer open={true} title="Employee Detail" subtitle="EMP-001" onClose={onClose}>
        <div>Drawer Content</div>
      </RecordDrawer>
    );
    expect(screen.getByText("Employee Detail")).toBeInTheDocument();
    expect(screen.getByText("Drawer Content")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Close detail drawer"));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("renders FinancePage tabs and new journal entry editor", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify([]), { status: 200, headers: { "Content-Type": "application/json" } })
    );

    render(<FinancePage />);
    expect(screen.getByText("Accounting, AP/AR & Financial Statements")).toBeInTheDocument();
    fireEvent.click(screen.getByText("New Journal Entry"));
    expect(screen.getByPlaceholderText("Entry # (JE-101)")).toBeInTheDocument();
    vi.restoreAllMocks();
  });

  it("renders DynamicCustomFields when fields are configured", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify([
          { id: "f1", entity_type: "CUSTOMER", field_key: "tier", label: "Customer Tier", field_type: "TEXT", is_required: true },
        ]),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );
    const onChange = vi.fn();
    render(<DynamicCustomFields entityType="CUSTOMER" values={{}} onChange={onChange} />);
    await waitFor(() => {
      expect(screen.getByText(/Customer Tier/)).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });
});
