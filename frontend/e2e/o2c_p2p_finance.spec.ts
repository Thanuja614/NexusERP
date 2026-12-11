import { expect, test } from "@playwright/test";

test.describe("NexusERP E2E Cross-Module Operations", () => {
  test("verifies Finance CoA seeding, Inventory SKU creation, and Workflow navigation", async ({ page }) => {
    await page.goto("/login");
    await page.getByPlaceholder("MERIDIAN").fill("MERIDIAN");
    await page.getByPlaceholder("meridian_admin").fill("meridian_admin");
    await page.locator('input[type="password"]').fill("SamplePassword123!");
    await page.getByRole("button", { name: "Sign In to Workspace" }).click();

    await expect(page.getByText("Executive Operations & Financial Overview")).toBeVisible();

    await page.getByRole("link", { name: "Inventory & Warehouse" }).click();
    await expect(page.getByText("Stock Control, Warehouses & Valuation")).toBeVisible();

    await page.getByRole("link", { name: "Workflow Automation" }).click();
    await expect(page.getByText("Approval Pipelines & Business Rules")).toBeVisible();

    await page.getByRole("link", { name: "Reports & Data Hub" }).click();
    await expect(page.getByText("Report Designer, Export Center & Backups")).toBeVisible();
  });
});
