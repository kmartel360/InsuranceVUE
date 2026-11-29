import { expect, test, type Page } from "@playwright/test";

async function setupAdminMocks(page: Page) {
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    const json = (body: unknown, status = 200) =>
      route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });

    if (path === "/api/auth/verify") {
      return json({
        user: {
          id: 1,
          email: "kevin@kmartel.com",
          username: "kevin",
          is_admin: true,
          roles: [{ id: 1, name: "Admin" }],
          permissions: ["*"],
        },
        csrf_token: "test-csrf",
      });
    }

    if (path === "/api/iam/overview") {
      return json({
        total_users: 2,
        active_users: 2,
        inactive_users: 0,
        admin_users: 1,
        unscoped_active_users: 1,
        unscoped_user_list: [{ id: 2, email: "alex@kmartel.com", username: "alex" }],
        active_sessions: 2,
        total_roles: 2,
        google_linked_users: 1,
        auth_providers: [{ id: "local", name: "Password", kind: "local", enabled: true }],
      });
    }

    if (path === "/api/users") {
      return json({
        data: [
          {
            id: 1,
            email: "kevin@kmartel.com",
            username: "kevin",
            first_name: "Kevin",
            last_name: "Martel",
            active: true,
            is_admin: true,
            user_level: "corporate",
            brokerage_id: 1,
            branch_id: 5,
            accessible_branch_ids: [],
            can_view_all_clients: true,
            can_manage_branches: true,
            roles: [{ id: 1, name: "admin" }],
            active_sessions: 2,
            google_linked: true,
            effective_access: {
              scope: "unrestricted",
              scope_label: "Unrestricted (Admin)",
              permissions: ["clients.read", "clients.write"],
              warnings: [],
            },
          },
          {
            id: 2,
            email: "alex@kmartel.com",
            username: "alex",
            first_name: "Alex",
            last_name: "Rivera",
            active: true,
            is_admin: false,
            user_level: "agent",
            brokerage_id: 1,
            branch_id: null,
            accessible_branch_ids: [],
            can_view_all_clients: false,
            can_manage_branches: false,
            roles: [],
            active_sessions: 0,
            google_linked: false,
            effective_access: {
              scope: "none",
              scope_label: "No Access",
              permissions: [],
              warnings: ["No branch assigned"],
            },
          },
        ],
        total: 2,
        page: 1,
        per_page: 25,
        total_pages: 1,
      });
    }

    if (path === "/api/iam/roles") {
      return json({
        data: [
          {
            id: 1,
            name: "admin",
            description: "System administrator",
            is_system: true,
            user_count: 1,
            permissions: ["clients.read", "clients.write"],
          },
        ],
      });
    }

    if (path === "/api/iam/permissions") {
      return json({
        data: [
          {
            key: "clients.read",
            label: "Read Clients",
            description: "View client accounts",
            group: "Clients",
          },
        ],
      });
    }

    if (path === "/api/iam/audit-logs") {
      return json({ data: [], total: 0, page: 1, per_page: 25, total_pages: 1 });
    }

    if (path.includes("/organizations/brokerages")) {
      return json({
        brokerages: [{ id: 1, name: "Martel Brokerage", is_active: true, branch_count: 1 }],
      });
    }

    if (path.includes("/organizations/branches")) {
      return json({
        branches: [
          { id: 5, name: "Ottawa Main", office_code: "OTT", brokerage_id: 1, is_active: true },
        ],
      });
    }

    return json({ data: [], items: [], total: 0, success: true });
  });
}

test.describe("Mobile admin interactivity", () => {
  test("IAM, brokerages, and branches pages are clickable and scrollable on mobile without Toast overlay blocking", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await setupAdminMocks(page);

    for (const path of ["/admin/iam", "/admin/brokerages", "/admin/branches"]) {
      await page.goto(path);
      await expect(page.locator("main")).toBeVisible();

      const toastCheck = await page.evaluate(() => {
        const toasts = [...document.querySelectorAll(".p-toast")];
        return {
          count: toasts.length,
          anyBlocking: toasts.some((el) => {
            const rect = el.getBoundingClientRect();
            return getComputedStyle(el).pointerEvents !== "none" && rect.height > 100;
          }),
        };
      });

      expect(toastCheck.count).toBe(1);
      expect(toastCheck.anyBlocking).toBe(false);
    }

    // Verify full interactivity on /admin/iam on mobile
    await page.goto("/admin/iam");
    await page.getByRole("button", { name: "Refresh" }).click();

    const scrolledY = await page.evaluate(() => {
      const main = document.querySelector("main")!;
      main.scrollTop = 240;
      return main.scrollTop;
    });
    expect(scrolledY).toBeGreaterThan(0);

    await page.getByRole("tab", { name: /Roles/i }).click();
    await expect(page.getByRole("button", { name: "Create Role" })).toBeVisible();

    await page.getByRole("tab", { name: /Users/i }).click();
    await page.getByRole("button", { name: "Configure user access" }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
  });
});
