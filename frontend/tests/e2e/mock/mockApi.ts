import type { Page, Route } from "@playwright/test";

const apiBaseUrl = "http://127.0.0.1:8000";

export interface MockApiState {
  executeQueryCalls: number;
  generateSqlCalls: number;
}

function fulfillJson(route: Route, status: number, body: unknown) {
  return route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  });
}

export async function registerMockApi(page: Page): Promise<MockApiState> {
  const state: MockApiState = {
    executeQueryCalls: 0,
    generateSqlCalls: 0,
  };

  await page.route(`${apiBaseUrl}/profiles`, async (route) => {
    await fulfillJson(route, 200, {
      profiles: [
        {
          profile_id: 1,
          profile_name: "Local Postgres QA",
          db_type: "postgresql",
          host: "127.0.0.1",
          port: 5432,
          database_name: "postgres",
          username: "postgres",
          ssl: false,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
        },
      ],
    });
  });

  await page.route(`${apiBaseUrl}/favorite-queries`, async (route) => {
    await fulfillJson(route, 200, {
      favorites: [
        {
          id: 10,
          profile_id: 1,
          title: "Recent orders",
          sql_text: "SELECT * FROM orders ORDER BY created_at DESC LIMIT 20",
          db_type: "postgresql",
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-02T00:00:00Z",
        },
      ],
    });
  });

  await page.route(`${apiBaseUrl}/query-history`, async (route) => {
    await fulfillJson(route, 200, {
      history: [
        {
          id: 31,
          profile_id: 1,
          db_type: "postgresql",
          sql_text: "SELECT id, email FROM customers LIMIT 5",
          executed_at: "2026-01-02T12:00:00Z",
          execution_ms: 18,
          success: true,
          error_message: null,
          row_count: 5,
        },
      ],
    });
  });

  await page.route(`${apiBaseUrl}/connections/create`, async (route) => {
    await fulfillJson(route, 200, {
      connection_id: "mock-connection-id",
      profile_id: 1,
      db_type: "postgresql",
      name: "Local Postgres QA",
      host: "127.0.0.1",
      port: 5432,
      database: "postgres",
      user: "postgres",
      message: "Pooled connection created.",
    });
  });

  await page.route(`${apiBaseUrl}/metadata/tables?**`, async (route) => {
    await fulfillJson(route, 200, {
      tables: [],
      items: [],
    });
  });

  await page.route(`${apiBaseUrl}/query/execute`, async (route) => {
    state.executeQueryCalls += 1;
    await fulfillJson(route, 400, {
      detail: {
        message: "Only SELECT statements are allowed.",
        errors: ["Blocked SQL keyword: DROP"],
      },
    });
  });

  await page.route(`${apiBaseUrl}/ai/generate-sql`, async (route) => {
    state.generateSqlCalls += 1;
    await fulfillJson(route, 200, {
      sql: "SELECT id, email FROM customers ORDER BY created_at DESC LIMIT 20",
      explanation: "Returns the most recent customers for review.",
      assumptions: ["customers has id, email, and created_at columns"],
    });
  });

  return state;
}
