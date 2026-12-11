import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AIDecisionPage } from "../modules/ai/AIDecisionPage";
import { WorkflowPage } from "../modules/workflow/WorkflowPage";

describe("Workflow & AI Workspace Components", () => {
  it("renders WorkflowPage and displays configured visual approval steps", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/workflows/definitions")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                id: "w1",
                code: "PO-APPROVAL",
                name: "High Value PO Approval",
                module: "PROCUREMENT",
                trigger_type: "THRESHOLD",
                trigger_event: "po.submitted",
                steps_json: [
                  { step_order: 1, step_name: "Manager Review", assigned_role: "INVENTORY_MANAGER" },
                  { step_order: 2, step_name: "CFO Signoff", assigned_role: "FINANCE_CONTROLLER" },
                ],
                visual_graph_json: {},
                is_active: true,
              },
            ]),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
    });

    render(<WorkflowPage />);
    await waitFor(() => {
      expect(screen.getByText("High Value PO Approval")).toBeInTheDocument();
      expect(screen.getByText("Manager Review")).toBeInTheDocument();
      expect(screen.getByText("CFO Signoff")).toBeInTheDocument();
    });
    vi.restoreAllMocks();
  });

  it("renders AIDecisionPage BI query bar and executes query", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          detected_intent: "EXECUTIVE_OVERVIEW",
          summary: "Revenue healthy across 2 branches.",
          recommendations: [],
        }),
        { status: 200 }
      )
    );
    render(<AIDecisionPage />);
    expect(screen.getByText("Natural-Language BI Assistant")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Analyze"));
    vi.restoreAllMocks();
  });
});
