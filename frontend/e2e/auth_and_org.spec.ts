import { expect, test } from "@playwright/test";

test.describe("NexusERP E2E Tenant Provisioning & Navigation", () => {
  test("provisions organization, signs in, and navigates core modules", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByText("Enterprise Sign In")).toBeVisible();

    await page.getByRole("button", { name: "Provision Tenant" }).click();
    const orgCode = `E2E${Date.now().toString().slice(-4)}`;
    await page.getByPlaceholder("ACME").fill(orgCode);
    await page.getByPlaceholder("USD").fill("USD");
    await page.getByPlaceholder("Acme Global Corp").fill("E2E Robotics Corp");
    await page.getByPlaceholder("Acme Global Corporation Inc.").fill("E2E Robotics Corp Inc.");
    await page.getByPlaceholder("acme_admin").fill("e2e_admin");
    await page.getByPlaceholder("Jane Doe").fill("E2E Admin");
    await page.getByPlaceholder("admin@acme.example.com").fill("e2e@example.com");
    await page.locator('input[type="password"]').fill("StrongPass123!");
    await page.getByRole("button", { name: "Create Tenant Organization" }).click();

    await expect(page.getByText(/provisioned/i)).toBeVisible();
    await page.locator('input[type="password"]').fill("StrongPass123!");
    await page.getByRole("button", { name: "Sign In to Workspace" }).click();

    await expect(page.getByText("Executive Operations & Financial Overview")).toBeVisible();
    await page.getByRole("link", { name: "Finance & Ledger" }).click();
    await expect(page.getByText("Accounting, AP/AR & Financial Statements")).toBeVisible();
    await page.getByRole("link", { name: "AI Decision Intelligence" }).click();
    await expect(page.getByText("Business Intelligence Assistant & Risk Models")).toBeVisible();
  });
});
