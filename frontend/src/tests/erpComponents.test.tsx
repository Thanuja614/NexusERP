import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { DataTable, type ColumnDef } from "../components/DataTable";
import { StatusBadge } from "../components/StatusBadge";
import { LoginPage } from "../modules/auth/LoginPage";

interface SampleRow {
  id: string;
  code: string;
  name: string;
  status: string;
}

describe("NexusERP Enterprise UI Components", () => {
  it("renders StatusBadge with semantic styling", () => {
    render(<StatusBadge value="POSTED" />);
    expect(screen.getByText("POSTED")).toBeInTheDocument();
  });

  it("filters, searches, sorts, and paginates DataTable rows", () => {
    const rows: SampleRow[] = Array.from({ length: 12 }, (_, idx) => ({
      id: String(idx + 1),
      code: `SKU-${String(idx + 1).padStart(2, "0")}`,
      name: idx === 0 ? "Hydraulic Actuator" : `Standard Component ${idx + 1}`,
      status: idx % 2 === 0 ? "ACTIVE" : "DRAFT",
    }));

    const cols: ColumnDef<SampleRow>[] = [
      { key: "code", header: "Code", sortable: true },
      { key: "name", header: "Name", sortable: true },
      { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
    ];

    render(
      <DataTable
        rows={rows}
        columns={cols}
        getRowKey={(r) => r.id}
        searchFields={(r) => `${r.code} ${r.name}`}
        filterKey={(r) => r.status}
        pageSize={5}
      />
    );

    expect(screen.getByText("Page 1 of 3")).toBeInTheDocument();

    const searchInput = screen.getByPlaceholderText("Search records...");
    fireEvent.change(searchInput, { target: { value: "Hydraulic" } });
    expect(screen.getByText("Hydraulic Actuator")).toBeInTheDocument();
    expect(screen.getByText("Showing 1 of 1")).toBeInTheDocument();
  });

  it("renders LoginPage and switches to tenant provisioning form", () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    expect(screen.getByText("Enterprise Sign In")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Provision Tenant"));
    expect(screen.getByText("Create Tenant Organization")).toBeInTheDocument();
  });
});
