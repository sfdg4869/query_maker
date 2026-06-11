import { expect, test } from "@playwright/test";

const liveDbConfig = {
  dbType: process.env.PLAYWRIGHT_LIVE_DB_TYPE ?? "",
  host: process.env.PLAYWRIGHT_LIVE_DB_HOST ?? "",
  port: process.env.PLAYWRIGHT_LIVE_DB_PORT ?? "",
  database: process.env.PLAYWRIGHT_LIVE_DB_NAME ?? "",
  user: process.env.PLAYWRIGHT_LIVE_DB_USER ?? "",
  password: process.env.PLAYWRIGHT_LIVE_DB_PASSWORD ?? "",
};

const liveDbReady = Object.values(liveDbConfig).every((value) => value.trim().length > 0);

test.describe("live DB smoke", () => {
  test.skip(
    !liveDbReady,
    "Set PLAYWRIGHT_LIVE_DB_TYPE, PLAYWRIGHT_LIVE_DB_HOST, PLAYWRIGHT_LIVE_DB_PORT, PLAYWRIGHT_LIVE_DB_NAME, PLAYWRIGHT_LIVE_DB_USER, and PLAYWRIGHT_LIVE_DB_PASSWORD to run live DB E2E tests.",
  );

  test("creates a pooled session against a live test database", async ({ page }) => {
    await page.goto("/");

    await page.getByLabel("DB type").selectOption(liveDbConfig.dbType);
    await page.getByLabel("Host").fill(liveDbConfig.host);
    await page.getByLabel("Port").fill(liveDbConfig.port);
    await page
      .getByLabel(liveDbConfig.dbType === "oracle" ? "Service name" : "Database")
      .fill(liveDbConfig.database);
    await page.getByLabel("User").fill(liveDbConfig.user);
    await page.getByLabel("Password").fill(liveDbConfig.password);

    await page.getByRole("button", { name: "Create pooled session" }).click();

    await expect(page.getByText("Connection ready")).toBeVisible();
    await expect(page.getByText("Active session:")).toBeVisible();
  });
});
