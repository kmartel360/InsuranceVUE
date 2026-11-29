import { expect, test, type Page } from "@playwright/test";

interface MockAuthOptions {
  authenticated?: boolean;
}

async function setupApiMocks(page: Page, options: MockAuthOptions = {}) {
  let isAuthed = options.authenticated ?? true;

  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    const method = route.request().method();

    const json = (body: unknown, status = 200) =>
      route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });

    if (path === "/api/auth/verify") {
      if (!isAuthed) return json({ error: "Unauthorized" }, 401);
      return json({
        user: {
          id: 1,
          email: "kevin@kmartel.com",
          username: "kevin",
          is_admin: true,
          brokerage_id: 1,
          branch_id: 5,
          roles: [{ id: 1, name: "Admin" }],
          permissions: ["*"],
        },
        csrf_token: "test-csrf",
      });
    }

    if (path === "/api/auth/login" && method === "POST") {
      isAuthed = true;
      return json({
        user: {
          id: 1,
          email: "kevin@kmartel.com",
          username: "kevin",
          is_admin: true,
          brokerage_id: 1,
          branch_id: 5,
          roles: [{ id: 1, name: "Admin" }],
          permissions: ["*"],
        },
        csrf_token: "test-csrf",
      });
    }

    if (path === "/api/auth/refresh") {
      return isAuthed ? json({ csrf_token: "test-csrf" }) : json({ error: "Unauthorized" }, 401);
    }

    if (path === "/api/members/101") {
      return json({
        success: true,
        data: {
          id: 101,
          member_type: "insured",
          first_name: "John",
          last_name: "Smith",
          version: 1,
          emails: [],
          phones: [],
          addresses: [],
          accounts: [{ customer_code: "SMITJ01", name: "Smith, John", member_type: "primary" }],
          policy_roles: [],
        },
      });
    }

    if (path === "/api/organizations/branches/5") {
      return json({
        success: true,
        branch: {
          id: 5,
          name: "Ottawa Main",
          office_code: "OTT",
          brokerage_id: 1,
          is_active: true,
        },
        brokerage: { id: 1, name: "Martel Brokerage" },
        users: [],
        stats: { total_users: 2, active_users: 2, total_policies: 10, monthly_premium: 5000 },
        brokerage_agreements: [],
        user_agreements: [],
      });
    }

    if (path === "/api/organizations/branches") {
      return json({
        branches: [
          { id: 5, name: "Ottawa Main", office_code: "OTT", brokerage_id: 1, is_active: true },
        ],
      });
    }

    if (path === "/api/organizations/brokerages") {
      return json({
        brokerages: [{ id: 1, name: "Martel Brokerage", is_active: true }],
      });
    }

    if (path.startsWith("/api/accounts/SMITJ01") || path.startsWith("/api/clients/SMITJ01")) {
      return json({
        id: 11,
        customer_code: "SMITJ01",
        name: "Smith, John",
        customer_type: "personal",
        is_active: true,
        is_prospect: false,
        email: "john@example.com",
        phone: "555-0101",
        city: "Ottawa",
        province: "ON",
        members: [],
        policies: [],
        activities: [],
      });
    }

    if (path.includes("settings/timezone")) {
      return json({ timezone: "America/Toronto" });
    }

    if (path.includes("work-queue") || path.includes("counts")) {
      return json({ total: 0, overdue: 0, due_today: 0, upcoming: 0, count: 0 });
    }

    if (path.includes("/policy-rewrite/earnings/2026-02")) {
      return json({
        month: "2026-02",
        total_commission: 1200,
        total_premium: 8500,
        transaction_count: 0,
        transactions: [],
      });
    }

    if (path.includes("/policy-rewrite/")) {
      return json({
        items: [],
        quotes: [],
        policies: [],
        renewals: [],
        months: [],
        transactions: [],
        summary: {},
        total: 0,
      });
    }

    if (path.includes("/coverage-builder-rewrite/")) {
      return json([]);
    }

    return json({
      success: true,
      data: [],
      items: [],
      results: [],
      clients: [],
      members: [],
      policies: [],
      quotes: [],
      prospects: [],
      activities: [],
      renewals: [],
      companies: [],
      agreements: [],
      users: [],
      roles: [],
      categories: [],
      templates: [],
      transactions: [],
      months: [],
      total: 0,
    });
  });
}

test.describe("Live navigation regressions", () => {
  test("deep-linked detail pages use safe in-app back navigation instead of exiting to about:blank", async ({
    browser,
  }) => {
    const cases: Array<{ path: string; backLabel: string; expectedPath: string }> = [
      {
        path: "/admin/branches/5",
        backLabel: "Back to branches",
        expectedPath: "/admin/branches",
      },
      {
        path: "/rewrite-earnings/2026-02",
        backLabel: "Back to earnings",
        expectedPath: "/rewrite-earnings",
      },
      {
        path: "/members/101",
        backLabel: "Back",
        expectedPath: "/accounts/SMITJ01",
      },
    ];

    for (const c of cases) {
      // Fresh context per deep link guarantees no prior in-app history entry
      const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
      const page = await ctx.newPage();
      await setupApiMocks(page);

      await page.goto(c.path);
      const backBtn = page.getByRole("button", { name: c.backLabel, exact: true });
      await expect(backBtn).toBeVisible();
      await backBtn.click();

      await expect(page).toHaveURL(new RegExp(`${c.expectedPath}$`));
      expect(page.url()).not.toBe("about:blank");

      await ctx.close();
    }
  });

  test("selecting a workspace from + New Tab replaces /new-tab so browser Back skips it", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await setupApiMocks(page);

    await page.goto("/dashboard");
    await page.locator("aside button", { hasText: "Renewals" }).click();
    await expect(page).toHaveURL(/\/rewrite-renewals$/);

    // 1. Leave /new-tab via NewTabPage workspace card
    await page.getByRole("button", { name: "Open new tab" }).click();
    await expect(page).toHaveURL(/\/new-tab$/);

    await page.locator("main button", { hasText: "Prospects" }).first().click();
    await expect(page).toHaveURL(/\/prospects$/);

    await page.goBack();
    await expect(page).toHaveURL(/\/rewrite-renewals$/);

    // 2. Leave /new-tab via sidebar navigation
    await page.getByRole("button", { name: "Open new tab" }).click();
    await expect(page).toHaveURL(/\/new-tab$/);

    await page.locator("aside button", { hasText: "Prospects" }).click();
    await expect(page).toHaveURL(/\/prospects$/);

    await page.goBack();
    await expect(page).toHaveURL(/\/rewrite-renewals$/);
  });

  test("closing an active tab does not leave a duplicate history entry on browser Back", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await setupApiMocks(page);

    await page.goto("/dashboard");
    await page.locator("aside button", { hasText: "Renewals" }).click();
    await expect(page).toHaveURL(/\/rewrite-renewals$/);

    // Ctrl+Click opens Prospects in a new workspace tab
    await page.locator("aside button", { hasText: "Prospects" }).click({ modifiers: ["Control"] });
    await expect(page).toHaveURL(/\/prospects$/);

    // Close the active Prospects tab -> returns to Renewals
    await page.getByRole("button", { name: "Close Prospects" }).click();
    await expect(page).toHaveURL(/\/rewrite-renewals$/);

    // A single browser Back click should go directly to /dashboard (never stuck on /rewrite-renewals)
    await page.goBack();
    await expect(page).toHaveURL(/\/dashboard$/);
  });

  test("signing in replaces /login in browser history so Back never returns to /login", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await setupApiMocks(page, { authenticated: false });

    await page.goto("/accounts/SMITJ01");
    await expect(page).toHaveURL(/\/login\?redirect=(?:\/|%2F)accounts(?:\/|%2F)SMITJ01/);

    await page.getByLabel(/username|email/i).fill("kevin");
    await page.locator('input[type="password"]').fill("secret123");
    await page.getByRole("button", { name: "Sign in", exact: true }).click();

    await expect(page).toHaveURL(/\/accounts\/SMITJ01$/);

    const historyBack = await page.evaluate(
      () => (window.history.state as { back?: string | null } | null)?.back ?? null,
    );
    expect(historyBack ?? "").not.toMatch(/^\/login/);
  });
});
