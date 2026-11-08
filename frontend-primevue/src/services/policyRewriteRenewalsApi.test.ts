import { afterEach, expect, it, vi } from "vite-plus/test";
import { policyRewriteRenewalsApi } from "./policyRewriteRenewalsApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), patch: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { get: mocks.get, patch: mocks.patch } }));
afterEach(() => vi.resetAllMocks());

it("loads expiring terms from the rewrite-only pipeline endpoint", async () => {
  const result = { terms: [{ id: 8, renewal_status: "pending" }], count: 1 };
  mocks.get.mockResolvedValue({ data: { success: true, data: result } });

  expect(await policyRewriteRenewalsApi.list({ month: "2026-12" })).toBe(result);
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/renewals", {
    params: { month: "2026-12" },
  });
});

it("updates a rewrite pipeline status with optimistic versioning", async () => {
  const result = { id: 8, version: 5, renewal_status: "contacted" as const };
  const payload = { version: 4, renewal_status: "contacted" as const };
  mocks.patch.mockResolvedValue({ data: { success: true, data: result } });

  expect(await policyRewriteRenewalsApi.updateStatus(8, payload)).toBe(result);
  expect(mocks.patch).toHaveBeenCalledExactlyOnceWith(
    "/policy-rewrite/renewals/8/status",
    payload,
  );
});
