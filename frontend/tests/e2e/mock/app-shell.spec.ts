import { expect, test, type Page } from "@playwright/test";

import { registerMockApi } from "./mockApi";

async function setSqlEditorValue(page: Page, sql: string) {
  const editor = page.getByTestId("sql-editor-panel").locator(".monaco-editor").first();
  await editor.click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.press("Backspace");
  await page.keyboard.insertText(sql);
}

test("loads the first screen with core panels and mock-backed lists", async ({ page }) => {
  await registerMockApi(page);
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Safe SQL workspace for PostgreSQL and Oracle" })).toBeVisible();
  await expect(page.getByTestId("connection-panel")).toBeVisible();
  await expect(page.getByLabel("Saved profiles")).toContainText("Local Postgres QA");
  await expect(page.getByTestId("sql-editor-panel")).toBeVisible();
  await expect(page.getByTestId("ai-prompt-panel")).toBeVisible();
  await expect(page.getByTestId("results-panel")).toBeVisible();
  await expect(page.getByTestId("favorite-queries-panel")).toContainText("Recent orders");
  await expect(page.getByTestId("query-history-panel")).toContainText("#31");
});

test("shows a backend safety-block message when dangerous SQL is executed", async ({ page }) => {
  await registerMockApi(page);
  await page.goto("/");

  await page.getByLabel("Password").fill("not-stored");
  await page.getByRole("button", { name: "Create pooled session" }).click();
  await expect(page.getByText("Pooled connection created. Active session: mock-connection-id")).toBeVisible();

  await setSqlEditorValue(page, "DROP TABLE customers");
  await page.getByRole("button", { name: "Execute SELECT" }).click();

  await expect(page.getByRole("alert")).toContainText("Only SELECT statements are allowed.");
  await expect(page.getByRole("alert")).toContainText("Blocked SQL keyword: DROP");
});

test("AI-generated SQL is inserted into the editor but not executed automatically", async ({ page }) => {
  const mockState = await registerMockApi(page);

  await page.goto("/");

  await page.getByRole("button", { name: "Generate SQL" }).click();

  await expect(page.getByText("Generated SQL was inserted into the editor. It was not executed.")).toBeVisible();
  await expect(page.getByText("No query executed yet.")).toBeVisible();
  await expect(page.getByText("Returns the most recent customers for review.")).toBeVisible();
  await expect(page.getByText("customers has id, email, and created_at columns")).toBeVisible();
  await expect(page.getByTestId("sql-editor-panel")).toContainText("SELECT id, email FROM customers");
  await expect.poll(() => mockState.generateSqlCalls).toBe(1);
  await expect.poll(() => mockState.executeQueryCalls).toBe(0);
});
