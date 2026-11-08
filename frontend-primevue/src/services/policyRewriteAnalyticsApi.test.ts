import { afterEach, expect, it, vi } from "vite-plus/test";
import { policyRewriteAnalyticsApi } from "./policyRewriteAnalyticsApi";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { get: mocks.get } }));
afterEach(() => vi.resetAllMocks());

it("loads rewrite earnings and month details from the rewrite reporting endpoints", async () => {
  const earnings = { fiscal_year: 2026, summary: { total: 72 }, monthly: [] };
  const detail = { month: "2026-02", transactions: [], total_commission: 0 };
  mocks.get
    .mockResolvedValueOnce({ data: { success: true, data: earnings } })
    .mockResolvedValueOnce({ data: { success: true, data: detail } });

  expect(await policyRewriteAnalyticsApi.getEarnings(2026)).toBe(earnings);
  expect(mocks.get).toHaveBeenNthCalledWith(
    1,
    "/policy-rewrite/analytics/earnings",
    { params: { fiscal_year: 2026 } },
  );
  expect(await policyRewriteAnalyticsApi.getEarningsMonthDetail("2026-02")).toBe(detail);
  expect(mocks.get).toHaveBeenNthCalledWith(
    2,
    "/policy-rewrite/analytics/earnings/month-details",
    { params: { month: "2026-02" } },
  );
});

it("loads a writer's rewrite book without calling legacy analytics", async () => {
  const book = { summary: { total_policies: 1 }, companies: [] };
  mocks.get.mockResolvedValue({ data: { success: true, data: book } });

  expect(await policyRewriteAnalyticsApi.getBookOfBusiness({ active_only: false })).toBe(book);
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith(
    "/policy-rewrite/analytics/book-of-business",
    { params: { active_only: false } },
  );
});
