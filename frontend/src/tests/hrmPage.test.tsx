import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { HRMPage } from "../modules/hrm/HRMPage";

describe("HRMPage Workspace", () => {
  it("loads employee rows and toggles new employee onboarding form", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/hrm/employees")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                id: "e1",
                employee_code: "EMP-100",
                first_name: "Maya",
                last_name: "Patel",
                work_email: "maya@acme.example.com",
                employment_type: "FULL_TIME",
                status: "ACTIVE",
                hire_date: "2026-01-10",
                hourly_cost_rate: "75.00",
                skills_json: ["SQL", "Finance"],
              },
            ]),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
    });

    render(<HRMPage />);
    await waitFor(() => {
      expect(screen.getByText("EMP-100")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText("Hire Employee"));
    expect(screen.getByPlaceholderText("EMP-101")).toBeInTheDocument();
    vi.restoreAllMocks();
  });
});
