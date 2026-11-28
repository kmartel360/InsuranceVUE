import { expect, test, type BrowserContext, type Page } from "@playwright/test";

const ACCESS_TOKEN = process.env.PLAYWRIGHT_ACCESS_TOKEN ?? "";
const CSRF_TOKEN = process.env.PLAYWRIGHT_CSRF_TOKEN ?? "e2e-csrf-token";
const EMAIL = process.env.PLAYWRIGHT_EMAIL ?? "";
const PASSWORD = process.env.PLAYWRIGHT_PASSWORD ?? "";
const HAS_AUTH = Boolean(ACCESS_TOKEN || (EMAIL && PASSWORD));

const SAMPLE_ACCOUNT_CODE = process.env.PLAYWRIGHT_ACCOUNT_CODE ?? "077115";
const SAMPLE_BOAT_ACCOUNT = process.env.PLAYWRIGHT_BOAT_ACCOUNT ?? "181926";
const SAMPLE_AUTO_ACCOUNT = process.env.PLAYWRIGHT_AUTO_ACCOUNT ?? "894487";
const SAMPLE_AUTO_QUOTE_ID = process.env.PLAYWRIGHT_AUTO_QUOTE_ID ?? "1938";
const SAMPLE_AUTO_POLICY_NUMBER = process.env.PLAYWRIGHT_AUTO_POLICY_NUMBER ?? "A97331388PLA";
const SAMPLE_HOME_ACCOUNT = process.env.PLAYWRIGHT_HOME_ACCOUNT ?? "899356";
const SAMPLE_HOME_QUOTE_ID = process.env.PLAYWRIGHT_HOME_QUOTE_ID ?? "1939";
const SAMPLE_BRANCH_ID = process.env.PLAYWRIGHT_BRANCH_ID ?? "2";

interface PageErrorCollector {
  pageErrors: string[];
  consoleErrors: string[];
  apiFailures: string[];
  assertClean: () => void;
}

function attachErrorCollectors(page: Page): PageErrorCollector {
  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const apiFailures: string[] = [];

  page.on("pageerror", (err) => {
    pageErrors.push(err.message);
  });

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const locUrl = msg.location().url || "";
      // Optional runtime /config.js (loaded by config-bootstrap.js) is only injected by Docker
      if (locUrl.endsWith("/config.js")) return;
      // Prod-cloned Google OAuth tokens encrypted with prod key fail closed with 403 locally
      if (locUrl.includes("/api/google-calendar/events") && msg.text().includes("403")) return;
      consoleErrors.push(`${msg.text()} (${locUrl || "unknown"})`);
    }
  });

  page.on("response", (res) => {
    const url = res.url();
    if (url.endsWith("/config.js")) return;
    const status = res.status();
    if (url.includes("/api/")) {
      if (url.includes("/api/google-calendar/events") && status === 403) return;
      if (status >= 500 || (status >= 400 && !url.includes("/auth/verify"))) {
        apiFailures.push(`${res.request().method()} ${new URL(url).pathname} -> ${status}`);
      }
    } else if (status >= 400) {
      apiFailures.push(`ASSET ${res.request().method()} ${new URL(url).pathname} -> ${status}`);
    }
  });

  return {
    pageErrors,
    consoleErrors,
    apiFailures,
    assertClean() {
      expect(pageErrors, `Uncaught page errors:\n${pageErrors.join("\n")}`).toEqual([]);
      expect(consoleErrors, `Console errors:\n${consoleErrors.join("\n")}`).toEqual([]);
      expect(apiFailures, `API 4xx/5xx failures:\n${apiFailures.join("\n")}`).toEqual([]);
    },
  };
}

async function authenticate(context: BrowserContext, page: Page, baseURL: string): Promise<void> {
  if (ACCESS_TOKEN) {
    const origin = new URL(baseURL);
    await context.addCookies([
      {
        name: "access_token",
        value: ACCESS_TOKEN,
        domain: origin.hostname,
        path: "/",
        httpOnly: true,
        sameSite: "Lax",
      },
      {
        name: "csrf_token",
        value: CSRF_TOKEN,
        domain: origin.hostname,
        path: "/",
        httpOnly: false,
        sameSite: "Lax",
      },
    ]);
    return;
  }

  await page.goto("/login");
  await page.getByLabel(/email/i).fill(EMAIL);
  await page.getByLabel(/password/i).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL(/\/dashboard/);
}

async function waitForPageReady(page: Page): Promise<void> {
  await page.waitForLoadState("domcontentloaded");
  await page.waitForTimeout(400);
}

test.describe("Authenticated E2E smoke suite", () => {
  test.skip(!HAS_AUTH, "Set PLAYWRIGHT_ACCESS_TOKEN (or PLAYWRIGHT_EMAIL/PASSWORD) to run authenticated smoke tests.");

  test("dashboard desk and core navigation routes load with zero errors", async ({
    context,
    page,
    baseURL,
  }) => {
    await authenticate(context, page, baseURL!);
    const errors = attachErrorCollectors(page);

    for (const path of [
      "/dashboard",
      "/prospects",
      "/activities",
      "/rewrite-renewals",
      "/rewrite-book-of-business",
      "/rewrite-earnings",
      "/commissions",
      "/email-templates",
    ]) {
      await page.goto(path, { waitUntil: "domcontentloaded" });
      await waitForPageReady(page);
      await expect(page).not.toHaveURL(/\/login/);
      await expect(page.getByRole("main")).toBeVisible();
    }

    errors.assertClean();
  });

  test("account detail (ClassicV2) and Boat account render all tabs cleanly", async ({
    context,
    page,
    baseURL,
  }) => {
    await authenticate(context, page, baseURL!);
    const errors = attachErrorCollectors(page);

    // Multi-policy account
    await page.goto(`/accounts/${SAMPLE_ACCOUNT_CODE}`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText(SAMPLE_ACCOUNT_CODE).first()).toBeVisible({ timeout: 15_000 });

    // Walk through Quotes / Activities / Documents / Policies tabs
    for (const tabName of ["Quotes", "Activities", "Documents", "Policies"]) {
      const tab = page.getByRole("tab", { name: new RegExp(tabName, "i") }).first();
      await expect(tab).toBeVisible({ timeout: 10_000 });
      await tab.click();
      await page.waitForTimeout(300);
    }

    // Account with an issued Boat policy (LOB id=13 whose legacy coverage_template_id was dropped)
    await page.goto(`/accounts/${SAMPLE_BOAT_ACCOUNT}`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText(SAMPLE_BOAT_ACCOUNT).first()).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("P39716615PWP").first()).toBeVisible({ timeout: 15_000 });

    errors.assertClean();
  });

  test("policy rewrite auto and home detail pages load cleanly", async ({
    context,
    page,
    baseURL,
  }) => {
    await authenticate(context, page, baseURL!);
    const errors = attachErrorCollectors(page);

    await page.goto(
      `/accounts/${SAMPLE_AUTO_ACCOUNT}/policy-rewrite/auto-quotes/${SAMPLE_AUTO_QUOTE_ID}`,
      { waitUntil: "domcontentloaded" },
    );
    await expect(page.getByText(SAMPLE_AUTO_POLICY_NUMBER).first()).toBeVisible({
      timeout: 15_000,
    });

    await page.goto(
      `/accounts/${SAMPLE_HOME_ACCOUNT}/policy-rewrite/home-quotes/${SAMPLE_HOME_QUOTE_ID}`,
      { waitUntil: "domcontentloaded" },
    );
    await expect(page.getByText("P96166388HAB").first()).toBeVisible({ timeout: 15_000 });

    errors.assertClean();
  });

  test("ActivityDialog populates rewrite policies and creates + cleans up an activity linked to a rewrite quote", async ({
    context,
    page,
    baseURL,
  }) => {
    await authenticate(context, page, baseURL!);
    const errors = attachErrorCollectors(page);

    // Open account with recent rewrite policy (id=1938 > legacy policy_term max id 781)
    await page.goto(`/accounts/${SAMPLE_AUTO_ACCOUNT}`, { waitUntil: "domcontentloaded" });
    await expect(page.getByText(SAMPLE_AUTO_ACCOUNT).first()).toBeVisible({ timeout: 15_000 });

    // Open Activities tab -> click "New Activity"
    const activitiesTab = page.getByRole("tab", { name: /activities/i }).first();
    await expect(activitiesTab).toBeVisible({ timeout: 10_000 });
    await activitiesTab.click();

    const newActivityBtn = page.getByRole("button", { name: /new activity/i }).first();
    await expect(newActivityBtn).toBeVisible({ timeout: 10_000 });
    await newActivityBtn.click();

    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible({ timeout: 10_000 });

    // Open Related Policy Select and verify the rewrite policy is populated
    const policySelect = dialog
      .locator("label", { hasText: /Related Policy/i })
      .locator("..")
      .locator(".p-select");
    await expect(policySelect).toBeVisible({ timeout: 10_000 });
    await policySelect.click();
    const policyOption = page
      .getByRole("option", { name: new RegExp(SAMPLE_AUTO_POLICY_NUMBER) })
      .first();
    await expect(policyOption).toBeVisible({ timeout: 10_000 });
    await policyOption.click();

    const testTitle = `Playwright E2E rewrite link check ${Date.now()}`;
    const titleInput = dialog
      .locator("label", { hasText: /^Title/i })
      .locator("..")
      .locator("input");
    await titleInput.fill(testTitle);

    const createResponsePromise = page.waitForResponse(
      (res) => res.url().includes("/api/activities") && res.request().method() === "POST",
    );
    await dialog.getByRole("button", { name: /^Create$/i }).click();
    const createRes = await createResponsePromise;
    expect(createRes.status(), "POST /api/activities should succeed with 201").toBe(201);

    const createdPayload = (await createRes.json()) as {
      id?: number;
      data?: { id?: number; related_policy_id?: number | null };
      related_policy_id?: number | null;
    };
    const createdId = createdPayload.data?.id ?? createdPayload.id;
    const linkedPolicyId =
      createdPayload.data?.related_policy_id ?? createdPayload.related_policy_id;
    expect(createdId).toBeTruthy();
    expect(linkedPolicyId, "Activity should link to a policy_rewrite_quotes.id").toBeGreaterThan(0);

    // Clean up the synthetic test activity so remote_dev_18 stays spotless
    const deleteRes = await page.request.delete(`${baseURL}/api/activities/${createdId}`, {
      headers: { "X-CSRF-Token": CSRF_TOKEN },
    });
    expect([200, 204]).toContain(deleteRes.status());

    errors.assertClean();
  });

  test("admin branch detail shows rewrite-only totals (no legacy double-counting) and admin pages load cleanly", async ({
    context,
    page,
    baseURL,
  }) => {
    await authenticate(context, page, baseURL!);
    const errors = attachErrorCollectors(page);

    // Branch Detail stats check (Milton = id 2)
    const branchResponsePromise = page.waitForResponse(
      (res) =>
        res.url().includes(`/api/organizations/branches/${SAMPLE_BRANCH_ID}`) &&
        res.request().method() === "GET",
    );
    await page.goto(`/admin/branches/${SAMPLE_BRANCH_ID}`, { waitUntil: "domcontentloaded" });
    const branchRes = await branchResponsePromise;
    expect(branchRes.status()).toBe(200);
    const branchData = (await branchRes.json()) as {
      stats?: { total_policies?: number; monthly_premium?: number };
    };
    expect(branchData.stats?.total_policies).toBe(691);
    expect(branchData.stats?.monthly_premium).toBe(57081);
    await expect(page.getByText("691").first()).toBeVisible({ timeout: 15_000 });

    // Admin pages touched by cleanup
    for (const path of [
      "/admin/lob",
      "/admin/document-categories",
      "/admin/policy-rewrite/document-templates",
      "/admin/coverage-builder-rewrite",
      "/admin/coverage-builder-rewrite/forms",
      "/admin/insurance-companies",
      "/admin/iam",
    ]) {
      await page.goto(path, { waitUntil: "domcontentloaded" });
      await waitForPageReady(page);
      await expect(page).not.toHaveURL(/\/login/);
    }

    // Confirm Boat LOB renders cleanly on /admin/lob
    await page.goto("/admin/lob", { waitUntil: "domcontentloaded" });
    await expect(page.getByText("Boat", { exact: true }).first()).toBeVisible({ timeout: 15_000 });

    errors.assertClean();
  });
});
